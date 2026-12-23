import logging
import random
import re
from datetime import date, datetime, timedelta

from django.conf import settings
from django.utils import timezone
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Locator, Page, expect

from automation.utils import close_price_modal, take_screenshot, validation

logger = logging.getLogger(__name__)

TOP_20_COUNTRIES = [
    "France",
    "Spain",
    "United States",
    "Turkey",
    "Italy",
    "China",
    "Mexico",
    "Japan",
    "Greece",
    "Germany",
    "United Kingdom",
    "Austria",
    "Thailand",
    "Portugal",
    "Saudi Arabia",
    "United Arab Emirates",
    "Malaysia",
    "Netherlands",
    "Poland",
    "Vietnam",
]


class HomePage:
    """Represent the Airbnb homepage and its search components."""

    def __init__(self, page: Page) -> None:
        self.page = page

        # Homepage elements
        self.homepage_content = page.locator("main#site-content")

        # Search elements
        self.search_bar = page.get_by_test_id("big-search")
        self.location_input = page.locator("#bigsearch-query-location-input")

        # Location suggestions
        self.suggestion_container = page.locator("#bigsearch-query-location-listbox")
        self.suggestion_items = self.suggestion_container.locator(
            '[role="option"][data-search-suggestion="true"]:visible'
        )

        # Date picker elements
        self.date_input = page.get_by_role("button", name=re.compile(r"^When\b"))

        self.date_picker = page.locator('[role="application"][aria-label="Calendar"]')

        self.month_headings = self.date_picker.locator("h2:visible")

        self.next_month_button = self.date_picker.locator(
            'button[aria-label^="Move forward"]'
        )

        self.selected_check_in = self.date_picker.locator(
            'button[aria-label*="Selected check-in date"]'
        )

        self.selected_check_out = self.date_picker.locator(
            'button[aria-label*="Selected checkout date"]'
        )

    def verify_homepage_and_setup_search(self) -> None:
        """Verify the homepage and initialize the location search."""

        # TC-01.01: Page load
        with validation(self.page, "home_page - Page load check") as result:
            self.page.goto(settings.BASE_URL, wait_until="load")
            result.comment = "Homepage loaded successfully."

        # TC-01.02: Price modal handling
        close_price_modal(self.page, "home_page")

        # TC-01.03: Homepage visibility
        with validation(self.page, "home_page - Homepage visibility check") as result:
            expect(self.homepage_content).to_be_visible()
            result.comment = "Homepage is visible."

        # TC-01.05: Random location selection
        selected_location: str | None = None

        with validation(
            self.page, "home_page - Random location selection check"
        ) as result:
            selected_location = random.choice(TOP_20_COUNTRIES)

            if not selected_location:
                raise ValueError("No valid location was selected.")

            result.comment = f"Randomly selected location: {selected_location}."

        # Capture screenshot before typing
        location_name = (
            selected_location.lower().replace(" ", "_")
            if selected_location
            else "unavailable"
        )

        take_screenshot(
            self.page,
            f"01_homepage_before_typing_{location_name}",
        )

        # Type the selected location
        if selected_location:
            try:
                self.location_input.click()
                self.location_input.press_sequentially(
                    selected_location,
                    delay=100,
                )
            except Exception:
                logger.exception("Failed to type location: %s", selected_location)

    def verify_search_suggestions(self) -> str | None:
        """Verify location suggestions and select a random location."""

        suggestion_count = 0
        clicked_location: str | None = None
        country_name = "unavailable"

        # TC-02.01: Suggestion visibility
        with validation(self.page, "home_page - Suggestion visibility check") as result:
            country = self.location_input.input_value().strip()
            country_name = country.lower().replace(" ", "_") or "unavailable"

            self.suggestion_items.first.wait_for(state="visible")
            suggestion_count = self.suggestion_items.count()

            if not suggestion_count:
                raise ValueError("No visible suggestions found.")

            result.comment = (
                f"Total visible suggestions for {country}: {suggestion_count}."
            )

        # Capture screenshot regardless of suggestion availability
        screenshot_status = "suggestions" if suggestion_count else "no_suggestions"

        take_screenshot(
            self.page,
            f"02_homepage_{screenshot_status}_{country_name}",
        )

        # Handle unavailable suggestions
        if not suggestion_count:
            remaining_checks = [
                "Map icon visibility check",
                "Location text check",
                "Random suggestion selection check",
                "Selected location consistency check",
            ]

            for check in remaining_checks:
                with validation(self.page, f"home_page - {check}"):
                    raise ValueError(
                        f"No suggestions appeared. Unable to perform {check}."
                    )

            return None

        # Validate each suggestion
        for index in range(suggestion_count):
            suggestion = self.suggestion_items.nth(index)
            position = index + 1

            map_icon = suggestion.locator(":scope > span svg")
            location_text = suggestion.locator("xpath=./div/div[1]")

            # TC-02.02: Map icon visibility
            with validation(
                self.page, "home_page - Map icon visibility check"
            ) as result:
                expect(
                    map_icon,
                    f"Suggestion {position}: Map icon is not visible.",
                ).to_be_visible()

                result.comment = f"Suggestion {position}: Map icon is visible."

            # TC-02.03: Location text
            with validation(self.page, "home_page - Location text check") as result:
                expect(
                    location_text,
                    f"Suggestion {position}: Location text is not visible.",
                ).to_be_visible()

                location_name = location_text.inner_text().strip()

                if not location_name:
                    raise ValueError(f"Suggestion {position}: Location text is empty.")

                result.comment = f"Suggestion {position}: {location_name}."

        # TC-02.04: Random suggestion selection
        with validation(
            self.page, "home_page - Random suggestion selection check"
        ) as result:
            random_index = random.randrange(suggestion_count)
            selected_suggestion = self.suggestion_items.nth(random_index)

            location_name = (
                selected_suggestion.locator("xpath=./div/div[1]").inner_text().strip()
            )

            if not location_name:
                raise ValueError("Selected suggestion has no location name.")

            selected_suggestion.click()
            clicked_location = location_name

            result.comment = (
                f"Clicked suggestion {random_index + 1}: {clicked_location}."
            )

        # TC-02.05: Selected location consistency
        with validation(
            self.page, "home_page - Selected location consistency check"
        ) as result:
            if not clicked_location:
                raise ValueError("No location was successfully selected.")

            expect(self.location_input).to_have_value(clicked_location)

            displayed_location = self.location_input.input_value()

            result.comment = (
                f"Expected location: {clicked_location}, "
                f"Actual location: {displayed_location}."
            )

        return clicked_location

    def _get_selected_date(self, locator: Locator) -> date | None:
        """Extract the selected date from a calendar element."""

        try:
            date_value = locator.get_attribute(
                "data-state--date-string",
                timeout=5000,
            )

            return date.fromisoformat(date_value) if date_value else None

        except (PlaywrightError, ValueError):
            logger.exception("Failed to extract selected date.")
            return None

    def verify_date_picker(self) -> tuple[date | None, date | None]:
        """Select dates and validate the displayed date range."""

        check_in: date | None = None
        check_out: date | None = None
        actual_check_in: date | None = None
        actual_check_out: date | None = None
        calendar_month: datetime | None = None
        check_in_selected = False

        # TC-03.01: Date picker visibility
        with validation(
            self.page, "home_page - Date picker visibility check"
        ) as result:
            expect(self.date_picker).to_be_visible()

            result.comment = "Date picker opened automatically and is visible."

        # Navigate to a random future month
        month_clicks = random.randint(3, 8)

        try:
            for _ in range(month_clicks):
                current_month = self.month_headings.first.inner_text()

                self.next_month_button.click()

                expect(self.month_headings.first).not_to_have_text(current_month)

            month_text = self.month_headings.first.inner_text().strip()
            calendar_month = datetime.strptime(month_text, "%B %Y")

        except (PlaywrightError, AssertionError, ValueError):
            logger.exception("Failed to navigate or extract calendar month.")

        # Generate check-in and checkout dates
        if calendar_month is not None:
            check_in = date(
                year=calendar_month.year,
                month=calendar_month.month,
                day=random.randint(1, 20),
            )

            check_out = check_in + timedelta(days=10)

        # TC-03.02: Check-in date selection
        with validation(
            self.page, "home_page - Check-in date selection check"
        ) as result:
            if check_in is None:
                raise ValueError("Check-in date is unavailable.")

            check_in_button = self.date_picker.locator(
                f'button[data-state--date-string="{check_in:%Y-%m-%d}"]'
            )

            check_in_button.click()

            expect(check_in_button).to_have_attribute(
                "aria-label", re.compile("Selected check-in date")
            )

            check_in_selected = True

            result.comment = f"Selected check-in date: {check_in:%d %B %Y}."

        # TC-03.03: Checkout date selection
        with validation(
            self.page, "home_page - Checkout date selection check"
        ) as result:
            if check_out is None:
                raise ValueError("Checkout date is unavailable.")

            if not check_in_selected:
                raise ValueError("Cannot select checkout because check-in failed.")

            check_out_button = self.date_picker.locator(
                f'button[data-state--date-string="{check_out:%Y-%m-%d}"]'
            )

            expect(check_out_button).to_have_attribute(
                "aria-label", re.compile("Select as checkout date")
            )

            check_out_button.click()

            result.comment = f"Clicked checkout date: {check_out:%d %B %Y}."

        # TC-03.04: Selected date range validation
        with validation(self.page, "home_page - Selected date range check") as result:
            if not self.date_picker.is_visible():
                self.date_input.click()

            expect(self.date_picker).to_be_visible()

            # Extract both dates independently
            actual_check_in = self._get_selected_date(self.selected_check_in)
            actual_check_out = self._get_selected_date(self.selected_check_out)

            if actual_check_in is None or actual_check_out is None:
                raise ValueError(
                    f"Displayed check-in: {actual_check_in}, "
                    f"Displayed checkout: {actual_check_out}."
                )

            today = timezone.localdate()
            stay_duration = (actual_check_out - actual_check_in).days

            if actual_check_in < today:
                raise ValueError(
                    f"Check-in date {actual_check_in} is earlier than today {today}."
                )

            if stay_duration != 10:
                raise ValueError(
                    f"Expected stay: 10 days, Actual stay: {stay_duration} days."
                )

            result.comment = (
                f"Check-in: {actual_check_in}, "
                f"Checkout: {actual_check_out}, "
                f"Stay duration: {stay_duration} days."
            )

        # TC-03.05: Check-in date consistency
        with validation(
            self.page, "home_page - Check-in date consistency check"
        ) as result:
            comment = (
                f"Selected check-in: {check_in}, Displayed check-in: {actual_check_in}."
            )

            if check_in is None or check_in != actual_check_in:
                raise ValueError(comment)

            result.comment = comment

        # TC-03.06: Checkout date consistency
        with validation(
            self.page, "home_page - Checkout date consistency check"
        ) as result:
            comment = (
                f"Selected checkout: {check_out}, "
                f"Displayed checkout: {actual_check_out}."
            )

            if check_out is None or check_out != actual_check_out:
                raise ValueError(comment)

            result.comment = comment

        # Capture screenshot
        if check_in is not None and check_out is not None:
            screenshot_name = f"03_date_picker_{check_in}_to_{check_out}"
        else:
            screenshot_name = "03_date_picker_unavailable"

        take_screenshot(self.page, screenshot_name)

        return check_in, check_out

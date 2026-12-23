import logging
import random

from django.conf import settings
from playwright.sync_api import Page, expect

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

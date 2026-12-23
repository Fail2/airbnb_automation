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

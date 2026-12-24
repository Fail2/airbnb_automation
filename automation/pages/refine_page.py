import logging
import re
from datetime import date, datetime
from urllib.parse import parse_qs, urlsplit

from django.utils import timezone
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Locator, Page, expect

from ..utils import close_modal, take_screenshot, validation

logger = logging.getLogger(__name__)


class RefinePage:
    """Handle Airbnb refine page validations."""

    def __init__(self, page: Page) -> None:
        self.page = page

        self.results_heading = page.get_by_test_id("stays-page-heading")

        self.date_input = page.get_by_test_id("little-search-date")

        self.guest_input = page.get_by_test_id("little-search-guests")

        self.listing_cards = page.locator('main [data-testid="card-container"]:visible')

        self.no_results = page.get_by_text(
            "No exact matches",
            exact=True,
        )

    def _get_displayed_dates(self) -> tuple[date, date]:
        """Extract check-in and checkout dates from the search bar."""

        text = self.date_input.inner_text(timeout=5000)
        text = " ".join(text.split())

        text = text.replace("–", "-").replace("—", "-")

        start, separator, end = text.partition("-")

        if not separator:
            raise ValueError(f"Invalid date format: {text}")

        start_date, _, start_year = start.strip().partition(",")
        end_date, _, end_year = end.strip().partition(",")

        # Use the current year when no year is displayed.
        end_year = end_year.strip() or str(timezone.localdate().year)
        start_year = start_year.strip() or end_year

        # Extract the check-in month and day.
        start_month, start_day = start_date.split()[-2:]

        # Use the check-in month when checkout month is missing.
        if end_date.strip().isdigit():
            end_date = f"{start_month} {end_date.strip()}"

        check_in = datetime.strptime(
            f"{start_month} {start_day} {start_year}",
            "%b %d %Y",
        ).date()

        check_out = datetime.strptime(
            f"{end_date.strip()} {end_year}",
            "%b %d %Y",
        ).date()

        return check_in, check_out

    def _get_product_id(self, card: Locator, index: int) -> str:
        """Extract the product ID from the listing URL."""

        try:
            link = card.locator('a[href*="/rooms/"]').first

            href = link.get_attribute("href", timeout=3000) or ""

            path = urlsplit(href).path

            product_id = path.partition("/rooms/")[2].partition("/")[0]

            if product_id.isdigit():
                return product_id

        except PlaywrightError:
            logger.exception(
                "Failed to extract product ID for listing %s.",
                index,
            )

        return f"unknown_listing_{index}"

    def _validate_listing(self, card: Locator, index: int) -> None:
        """Validate listing title, price and image URL independently."""

        product_id = self._get_product_id(card, index)

        # TC-05.09: Listing title check
        with validation(
            self.page,
            f"refine_page - Product Title check",
        ) as result:
            title = (
                card.get_by_test_id("listing-card-title")
                .inner_text(timeout=3000)
                .strip()
            )

            assert title, "Listing title is empty."

            result.comment = f"Product Id:{product_id}\nTitle: {title}"

        # TC-05.10: Listing price check
        with validation(
            self.page,
            f"refine_page - Product Price check",
        ) as result:
            price_button = (
                card.get_by_test_id("price-availability-row").locator("button").first
            )

            price_text = price_button.inner_text(timeout=3000)
            price_text = " ".join(price_text.split())

            section, separator, original = price_text.partition("originally")

            section = section.partition(" for ")[0]

            prices = [price.strip() for price in section.split("$")[1:]]

            assert len(prices) in (1, 2), f"Unexpected price format: {price_text}"

            original_price = None
            current_price = prices[0]

            if separator:
                # Discounted price with the originally label.
                assert "$" in original, f"Original price missing: {price_text}"

                original_price = original.rpartition("$")[2].strip()

            elif len(prices) == 2 and prices[0] != prices[1]:
                # Discounted price without the originally label.
                original_price, current_price = prices

            # Validate extracted prices.
            for price in (current_price, original_price):
                if price is not None:
                    assert price.replace(",", "").replace(".", "", 1).isdigit(), (
                        f"Invalid price: {price_text}"
                    )

            if original_price is not None:
                result.comment = (
                    f"Product Id: {product_id}\n"
                    f"Original price: ${original_price}, "
                    f"Discounted price: ${current_price}"
                )
            else:
                result.comment = f"Product Id: {product_id}\nPrice: ${current_price}"

        # TC-05.11: Listing image URL check
        with validation(
            self.page,
            f"refine_page - Product Image URL check",
        ) as result:
            image = card.get_by_test_id("listing-image").locator("img").first

            image.scroll_into_view_if_needed(timeout=5000)

            expect(image).to_have_attribute(
                "src",
                re.compile(r"^https?://"),
                timeout=5000,
            )

            image_url = image.get_attribute("src", timeout=3000)

            assert image_url, "Listing image URL is missing."

            result.comment = f"Product Id: {product_id}\nImage URL: {image_url}"

    def verify_refine_page(
        self,
        check_in: date | None,
        check_out: date | None,
        guest_count: int | None,
    ) -> list[Locator]:
        """Validate refine page search criteria and listing cards."""

        listing_cards: list[Locator] = []

        # Wait for the refine page.
        try:
            self.results_heading.or_(self.no_results).first.wait_for(
                state="attached",
                timeout=15000,
            )

            refine_page_available = True

        except PlaywrightError:
            refine_page_available = False

        # TC-05.01: Modal check
        if refine_page_available:
            close_modal(self.page, "refine_page")

        # TC-05.02: Page load check
        with validation(
            self.page,
            "refine_page - Page load check",
        ) as result:
            assert refine_page_available, "Refine page did not load."

            expect(self.listing_cards.or_(self.no_results).first).to_be_visible(
                timeout=15000
            )

            listing_cards = self.listing_cards.all()

            message = (
                "No exact matches."
                if self.no_results.is_visible()
                else "Refine page loaded successfully."
            )

            result.comment = f"{message} Found {len(listing_cards)} listing cards."

        # Extract displayed dates.
        displayed_check_in = None
        displayed_check_out = None

        if refine_page_available:
            try:
                displayed_check_in, displayed_check_out = self._get_displayed_dates()

            except (PlaywrightError, ValueError):
                logger.exception("Failed to extract displayed dates.")

        # TC-05.03 and TC-05.04: UI date validation
        dates = [
            ("check-in", check_in, displayed_check_in),
            ("check-out", check_out, displayed_check_out),
        ]

        for label, selected, displayed in dates:
            with validation(
                self.page,
                f"refine_page - UI {label} date check",
            ) as result:
                assert selected is not None, f"Selected {label} is unavailable."

                assert displayed is not None, f"Displayed {label} is unavailable."

                comment = f"Selected: {selected}, Displayed: {displayed}"

                assert selected == displayed, comment

                result.comment = comment

        # TC-05.05: UI guest count check
        with validation(
            self.page,
            "refine_page - UI guest count check",
        ) as result:
            assert refine_page_available, "Refine page is unavailable."

            assert guest_count is not None, "Selected guest count is unavailable."

            guest_text = self.guest_input.inner_text(timeout=5000)
            guest_text = " ".join(guest_text.lower().split())

            count_text, separator, _ = guest_text.rpartition(" guest")

            assert separator and count_text, f"Guest count is missing: {guest_text}"

            displayed_guests = int(count_text.split()[-1])

            comment = (
                f"Selected guests: {guest_count}, Displayed guests: {displayed_guests}"
            )

            assert guest_count == displayed_guests, comment

            result.comment = comment

        # Extract URL query parameters.
        params = parse_qs(
            urlsplit(self.page.url).query,
            keep_blank_values=True,
        )

        # TC-05.06 and TC-05.07: URL date validation
        url_dates = [
            ("check-in", "checkin", check_in),
            ("check-out", "checkout", check_out),
        ]

        for label, key, selected in url_dates:
            with validation(
                self.page,
                f"refine_page - URL {label} date check",
            ) as result:
                assert refine_page_available, "Refine page is unavailable."

                assert selected is not None, f"Selected {label} is unavailable."

                url_date = params.get(key, [None])[0]

                comment = f"Selected: {selected}, URL {label}: {url_date}"

                assert selected.isoformat() == url_date, comment

                result.comment = comment

        # TC-05.08: URL guest count check
        with validation(
            self.page,
            "refine_page - URL guest count check",
        ) as result:
            assert refine_page_available, "Refine page is unavailable."

            assert guest_count is not None, "Selected guest count is unavailable."

            if "adults" in params:
                adults = int(params["adults"][0])
                children = int(params.get("children", ["0"])[0])

                url_guests = adults + children

            else:
                assert "guests" in params, "Guest count missing from URL."

                url_guests = int(params["guests"][0])

            comment = f"Selected guests: {guest_count}, URL guests: {url_guests}"

            assert guest_count == url_guests, comment

            result.comment = comment

        # Capture viewport screenshot before listing validation.
        take_screenshot(
            self.page,
            f"step_05_refine_page_{len(listing_cards)}_listings",
        )

        # Validate each listing independently.
        for index, card in enumerate(listing_cards, start=1):
            self._validate_listing(card, index)

        return listing_cards

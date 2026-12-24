import logging
from datetime import date
from urllib.parse import parse_qs, urlsplit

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

        self.listing_cards = page.locator(
            'main [data-testid="card-container"]:visible'
        )

        self.no_results = page.get_by_text(
            "No exact matches",
            exact=True,
        )

    def _get_displayed_dates(self) -> tuple[str, str]:
        """Extract check-in and checkout dates from the search bar."""

        text = self.date_input.inner_text(timeout=5000)
        text = " ".join(text.split())

        text = text.replace("–", "-").replace("—", "-")

        check_in, separator, check_out = text.partition("-")

        if not separator:
            raise ValueError(f"Invalid date format: {text}")

        start_date, _, start_year = check_in.strip().partition(",")
        end_date, _, end_year = check_out.strip().partition(",")

        start_month, start_day = start_date.split()[-2:]

        if len(end_date.split()) == 1:
            end_month = start_month
            end_day = end_date.strip()
        else:
            end_month, end_day = end_date.split()

        start_year = start_year.strip()
        end_year = end_year.strip()

        if not start_year and end_year:
            start_year = end_year

            if start_month == "Dec" and end_month == "Jan":
                start_year = str(int(end_year) - 1)

        displayed_check_in = f"{start_month[:3]} {int(start_day)}"
        displayed_check_out = f"{end_month[:3]} {int(end_day)}"

        if start_year:
            displayed_check_in += f", {start_year}"

        if end_year:
            displayed_check_out += f", {end_year}"

        return displayed_check_in, displayed_check_out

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
            f"refine_page - {product_id} - Title check",
        ) as result:
            title = (
                card.get_by_test_id("listing-card-title")
                .inner_text(timeout=3000)
                .strip()
            )

            assert title, "Listing title is empty."

            result.comment = f"Title: {title}"

        # TC-05.10: Listing price check
        with validation(
            self.page,
            f"refine_page - {product_id} - Price check",
        ) as result:
            price_button = (
                card.get_by_test_id("price-availability-row")
                .locator("button")
                .first
            )

            price_text = price_button.inner_text(timeout=3000)
            price_text = " ".join(price_text.split())

            price_section = price_text.partition(" for ")[0]

            prices = price_section.split("$")[1:]
            prices = [price.strip() for price in prices]

            assert len(prices) in (1, 2), (
                f"Unexpected price format: {price_text}"
            )

            for price in prices:
                assert price.replace(",", "").replace(".", "", 1).isdigit(), (
                    f"Invalid price: {price_text}"
                )

            if len(prices) == 2:
                original_price, discounted_price = prices

                result.comment = (
                    f"Original price: ${original_price}, "
                    f"Discounted price: ${discounted_price}"
                )
            else:
                result.comment = f"Price: ${prices[0]}"

        # TC-05.11: Listing image URL check
        with validation(
            self.page,
            f"refine_page - {product_id} - Image URL check",
        ) as result:
            image = card.get_by_test_id("listing-image").locator("img").first

            image.scroll_into_view_if_needed(timeout=5000)

            expect(
                image.locator("xpath=self::img[starts-with(@src, 'http')]")
            ).to_be_attached(timeout=5000)

            image_url = image.get_attribute("src", timeout=3000)

            assert image_url, "Listing image URL is missing."

            assert image_url.startswith(("https://", "http://")), (
                f"Invalid image URL: {image_url}"
            )

            result.comment = f"Image URL: {image_url}"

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


        # TC-05.01: Price modal check
        if refine_page_available:
            close_modal(self.page, "refine_page")

        # TC-05.02: Page load check
        with validation(
            self.page,
            "refine_page - Page load check",
        ) as result:
            assert refine_page_available, "Refine page did not load."

            expect(
                self.listing_cards.or_(self.no_results).first
            ).to_be_visible(timeout=15000)

            listing_cards = self.listing_cards.all()

            if self.no_results.is_visible():
                result.comment = (
                    f"No exact matches. "
                    f"Found {len(listing_cards)} listing cards."
                )
            else:
                result.comment = (
                    f"Refine page loaded successfully. "
                    f"Found {len(listing_cards)} listing cards."
                )

        # Extract displayed dates.
        displayed_check_in = None
        displayed_check_out = None

        if refine_page_available:
            try:
                displayed_check_in, displayed_check_out = (
                    self._get_displayed_dates()
                )

            except (PlaywrightError, ValueError):
                logger.exception("Failed to extract displayed dates.")


        # TC-05.03: UI check-in date check
        with validation(
            self.page,
            "refine_page - UI check-in date check",
        ) as result:
            assert check_in is not None, "Selected check-in is unavailable."

            assert displayed_check_in, (
                f"Selected: {check_in}, displayed check-in unavailable."
            )

            selected = f"{check_in:%b} {check_in.day}"

            if "," in displayed_check_in:
                selected += f", {check_in.year}"

            comment = (
                f"Selected: {selected}, "
                f"Displayed: {displayed_check_in}"
            )

            assert selected == displayed_check_in, comment

            result.comment = comment

        # TC-05.04: UI checkout date check
        with validation(
            self.page,
            "refine_page - UI check-out date check",
        ) as result:
            assert check_out is not None, "Selected checkout is unavailable."

            assert displayed_check_out, (
                f"Selected: {check_out}, displayed checkout unavailable."
            )

            selected = f"{check_out:%b} {check_out.day}"

            if "," in displayed_check_out:
                selected += f", {check_out.year}"

            comment = (
                f"Selected: {selected}, "
                f"Displayed: {displayed_check_out}"
            )

            assert selected == displayed_check_out, comment

            result.comment = comment

        # TC-05.05: UI guest count check
        with validation(
            self.page,
            "refine_page - UI guest count check",
        ) as result:
            assert refine_page_available, "Refine page is unavailable."

            assert guest_count is not None, (
                "Selected guest count is unavailable."
            )

            guest_text = self.guest_input.inner_text(timeout=5000)
            guest_text = " ".join(guest_text.lower().split())

            count_text, separator, _ = guest_text.rpartition(" guest")

            assert separator and count_text, (
                f"Guest count is missing: {guest_text}"
            )

            displayed_guests = int(count_text.split()[-1])

            comment = (
                f"Selected guests: {guest_count}, "
                f"Displayed guests: {displayed_guests}"
            )

            assert guest_count == displayed_guests, comment

            result.comment = comment

        # Extract URL query parameters.
        params = parse_qs(
            urlsplit(self.page.url).query,
            keep_blank_values=True,
        )

        # TC-05.06: URL check-in date check
        with validation(
            self.page,
            "refine_page - URL check-in date check",
        ) as result:
            assert refine_page_available, "Refine page is unavailable."

            assert check_in is not None, "Selected check-in is unavailable."

            url_check_in = params.get("checkin", [None])[0]

            comment = (
                f"Selected: {check_in}, "
                f"URL check-in: {url_check_in}"
            )

            assert check_in.isoformat() == url_check_in, comment

            result.comment = comment

        # TC-05.07: URL checkout date check
        with validation(
            self.page,
            "refine_page - URL check-out date check",
        ) as result:
            assert refine_page_available, "Refine page is unavailable."

            assert check_out is not None, "Selected checkout is unavailable."

            url_check_out = params.get("checkout", [None])[0]

            comment = (
                f"Selected: {check_out}, "
                f"URL checkout: {url_check_out}"
            )

            assert check_out.isoformat() == url_check_out, comment

            result.comment = comment

        # TC-05.08: URL guest count check
        with validation(
            self.page,
            "refine_page - URL guest count check",
        ) as result:
            assert refine_page_available, "Refine page is unavailable."

            assert guest_count is not None, (
                "Selected guest count is unavailable."
            )

            if "adults" in params:
                adults = int(params["adults"][0])
                children = int(params.get("children", ["0"])[0])

                url_guests = adults + children

            else:
                assert "guests" in params, "Guest count missing from URL."

                url_guests = int(params["guests"][0])

            comment = (
                f"Selected guests: {guest_count}, "
                f"URL guests: {url_guests}"
            )

            assert guest_count == url_guests, comment

            result.comment = comment

        # Capture viewport screenshot.
        take_screenshot(
            self.page,
            f"step_05_refine_page_{len(listing_cards)}_listings",
        )

        # Validate each listing independently.
        for index, card in enumerate(listing_cards, start=1):
            self._validate_listing(card, index)

        return listing_cards
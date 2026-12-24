import json
import random
from urllib.parse import urlsplit

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Locator, Page, expect

from ..utils import close_modal, take_screenshot, validation


class DetailsPage:
    """Handle property details page validations."""

    def __init__(self, page: Page) -> None:
        self.page = page

    def _get_product_id(self, card: Locator) -> str:
        """Extract the product ID from the listing URL."""

        href = card.locator('a[href*="/rooms/"]').first.get_attribute(
            "href",
            timeout=3000,
        )

        path = urlsplit(href or "").path

        return path.partition("/rooms/")[2].partition("/")[0] or "unknown"

    def _get_image_urls(self, details_page: Page) -> list[str]:
        """Collect unique image URLs from the photo gallery."""

        show_all_photos = details_page.get_by_role(
            "button",
            name="Show all photos",
            exact=True,
        )

        show_all_photos.click()

        images = details_page.locator('[data-testid="photo-viewer-section"] img')

        expect(images.first).to_be_visible(timeout=10000)

        image_urls: set[str] = set()
        index = 0

        while index < images.count():
            image = images.nth(index)

            image.scroll_into_view_if_needed(timeout=5000)

            src = image.get_attribute("src")

            if src and src.startswith(("https://", "http://")):
                image_urls.add(src)

            index += 1

        return sorted(image_urls)

    def verify_details_page(self, listing_cards: list[Locator]) -> None:
        """Select a random listing and validate its details page."""

        # TC-06.01: Listing availability check
        with validation(
            self.page,
            "refine_page - Listing availability check",
        ) as result:
            assert listing_cards, "No listing cards found."

            result.comment = f"Total listings: {len(listing_cards)}"

        if not listing_cards:
            take_screenshot(
                self.page,
                "step_06_refine_page_no_listings",
            )
            return

        selected_card = random.choice(listing_cards)
        product_id = "unknown"

        try:
            product_id = self._get_product_id(selected_card)

            # Open the selected listing in a new tab.
            with self.page.expect_popup(timeout=15000) as popup:
                selected_card.click()

            details_page = popup.value

            details_page.wait_for_load_state(
                "domcontentloaded",
                timeout=30000,
            )

        except PlaywrightError:
            with validation(
                self.page,
                f"details_page - Page Dom Content load check",
            ):
                raise

            return

        # TC-06.02: Modal check
        close_modal(details_page, "details_page")

        # TC-06.03: Details page load check
        with validation(
            details_page,
            f"details_page - Page load check",
        ) as result:
            expect(details_page.locator("main")).to_be_visible(
                timeout=10000,
            )

            result.comment = f"Product Id: {product_id}\nDetails page loaded successfully."

        # TC-06.04: Property title check
        with validation(
            details_page,
            f"details_page - Product Title check",
        ) as result:
            title = (
                details_page.locator("main h1").first.inner_text(timeout=5000).strip()
            )

            assert title, "Property title is empty."

            result.comment = f"Product Id: {product_id}\nTitle: {title}"

        # TC-06.05: Property subtitle check
        with validation(
            details_page,
            f"details_page - Product Subtitle check",
        ) as result:
            subtitle = (
                details_page.locator("main h2").first.inner_text(timeout=5000).strip()
            )

            assert subtitle, "Property subtitle is empty."

            result.comment = f"Product Id: {product_id}\nSubtitle: {subtitle}"

        # Capture the details page before opening the gallery.
        take_screenshot(
            details_page,
            f"step_06_details_page_{product_id}",
        )

        # TC-06.06: Gallery image URLs check
        with validation(
            details_page,
            f"details_page - Product Gallery image URLs check",
        ) as result:
            image_urls = self._get_image_urls(details_page)

            assert image_urls, "No gallery image URLs found."

            result.comment = (
                f"Product Id: {product_id}\n"
                f"Total images: {len(image_urls)}\n"
                f"Image URLs:\n{json.dumps(image_urls, indent=4)}"
            )

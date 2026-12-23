from django.conf import settings
from playwright.sync_api import sync_playwright

from automation.pages.home_page import HomePage


def run_tests() -> None:
    """Initialize the browser and execute the automation journey."""

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            headless=settings.BROWSER_HEADLESS,
            slow_mo=settings.BROWSER_SLOW_MO,
            args=["--start-maximized"],
        )

        try:
            context = browser.new_context(no_viewport=True)

            try:
                context.set_default_timeout(settings.BROWSER_TIMEOUT)

                page = context.new_page()

                home_page = HomePage(page)

                # Step 01
                home_page.verify_homepage_and_setup_search()

                # Step 02
                home_page.verify_search_suggestions()

                # Step 03
                check_in, check_out = home_page.verify_date_picker()

                # Step 04
                guest_count = home_page.verify_guest_picker()

                # Temporary verification
                print(f"Check-in: {check_in}")
                print(f"Checkout: {check_out}")
                print(f"Guests: {guest_count}")

                page.pause()
            finally:
                context.close()

        finally:
            browser.close()

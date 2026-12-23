import logging
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass

from django.conf import settings
from django.db import connections
from django.utils import timezone
from playwright.sync_api import Page, expect
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from automation.models import TestResult

logger = logging.getLogger(__name__)


def save_result(
    test_case: str,
    url: str,
    passed: bool,
    comment: str,
) -> None:
    """Save a test result in a separate database thread."""

    def create_result() -> None:
        try:
            TestResult.objects.create(
                test_case=test_case,
                url=url,
                passed=passed,
                comment=comment,
            )
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=1) as executor:
        executor.submit(create_result).result()


@dataclass
class ValidationResult:
    comment: str = "Validation passed."


@contextmanager
def validation(
    page: Page,
    test_case: str,
) -> Iterator[ValidationResult]:
    """Execute a validation and persist its result."""

    result = ValidationResult()
    url = page.url

    try:
        yield result

    except Exception as error:
        passed = False
        result.comment = f"{type(error).__name__}: {error}"

    else:
        passed = True

    try:
        save_result(
            test_case=test_case,
            url=url,
            passed=passed,
            comment=result.comment,
        )
    except Exception:
        logger.exception("Failed to save result for %s", test_case)


def close_price_modal(page: Page, page_name: str) -> None:
    """Close the price modal if it appears on the current page."""

    with validation(page, f"{page_name} - Price modal check") as result:
        modal = page.locator('[role="dialog"][aria-label*="one price for your trip"]')
        close_button = modal.locator('button[aria-label="Close"]')

        try:
            modal.wait_for(state="visible", timeout=3000)
        except PlaywrightTimeoutError:
            result.comment = "No price modal appeared."
            return

        close_button.click()
        expect(modal).to_be_hidden()

        result.comment = "Price modal closed successfully."


def take_screenshot(page: Page, name: str) -> None:
    """Capture a viewport screenshot with a timestamp."""

    try:
        screenshot_dir = settings.BASE_DIR / "screenshots"
        screenshot_dir.mkdir(parents=True, exist_ok=True)

        timestamp = timezone.localtime().strftime("%Y%m%d_%H%M%S")
        filename = f"{name}_{timestamp}.png"

        page.screenshot(
            path=screenshot_dir / filename,
        )

    except Exception:
        logger.exception("Failed to capture screenshot: %s", name)

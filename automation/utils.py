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


def close_modal(page: Page, page_name: str) -> None:
    """Close a visible dialog if one appears on the page."""

    with validation(page, f"{page_name} - Modal check") as result:
        modal = page.locator(
            'xpath=//*[@role="dialog" or self::dialog]'
        ).filter(visible=True)

        try:
            modal.wait_for(state="visible", timeout=5000)

        except PlaywrightTimeoutError:
            result.comment = "No modal appeared within 5 seconds."
            return

        modal_name = modal.get_attribute("aria-label") or "Unknown modal"

        close_button = modal.locator(
            'xpath=.//button[@aria-label="Close"]'
        )

        close_button.click(timeout=5000)

        expect(modal).to_be_hidden(timeout=5000)

        result.comment = f"Modal closed successfully. Modal: {modal_name}"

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


def enable_click_indicator(page: Page) -> None:
    """Display a red circle at every mouse click position."""

    page.add_init_script(
        """
        document.addEventListener("pointerdown", (event) => {
            const circle = document.createElement("div");

            Object.assign(circle.style, {
                position: "fixed",
                left: `${event.clientX}px`,
                top: `${event.clientY}px`,
                width: "30px",
                height: "30px",
                backgroundColor: "rgba(255, 0, 0, 0.5)",
                border: "3px solid red",
                borderRadius: "50%",
                transform: "translate(-50%, -50%)",
                pointerEvents: "none",
                zIndex: "2147483647"
            });

            document.body.appendChild(circle);

            setTimeout(() => circle.remove(), 1500);
        }, true);
        """
    )
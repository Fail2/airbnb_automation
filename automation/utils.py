import logging
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from playwright.sync_api import Page

from automation.models import TestResult


def save_result(
    test_case: str,
    url: str,
    passed: bool,
    comment: str,
) -> None:
    """Save an individual validation result to the database."""

    TestResult.objects.create(
        test_case=test_case,
        url=url,
        passed=passed,
        comment=comment,
    )


logger = logging.getLogger(__name__)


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

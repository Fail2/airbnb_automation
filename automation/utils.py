from automation.models import TestResult
from pathlib import Path

from django.conf import settings
from django.utils import timezone
from playwright.sync_api import Page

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


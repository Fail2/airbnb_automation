import csv
from urllib.parse import urlsplit

from django.contrib import admin
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from django.utils.html import format_html

from .models import TestResult


@admin.register(TestResult)
class TestResultAdmin(admin.ModelAdmin):
    """Configure the admin interface for automation test results."""

    list_display = ("id", "test_case", "display_url", "passed", "comment",)

    list_filter = ("passed","test_case")

    search_fields = ("test_case", "url", "comment",)

    ordering = ("-created_at","-id",)

    list_per_page = 50

    actions = ("export_csv",)

    @admin.action(description="Export selected test results as CSV", permissions=["view"])
    def export_csv(
        self, request: HttpRequest, queryset: QuerySet[TestResult]
    ) -> HttpResponse:
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="test-results.csv"'
        writer = csv.writer(response)
        writer.writerow(["ID", "Test case", "URL", "Status", "Comment", "Created at"])
        for result in queryset.iterator():
            # Keep externally sourced text from being interpreted as a spreadsheet formula.
            test_case, url, comment = (
                "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value
                for value in (result.test_case, result.url, result.comment)
            )
            writer.writerow([
                result.pk, test_case, url, "Pass" if result.passed else "Fail",
                comment, result.created_at.isoformat(),
            ])
        return response

    @admin.display(description="URL", ordering="url")
    def display_url(self, obj: TestResult) -> str:
        """Display the domain and open the original URL in a new tab."""

        if not obj.url:
            return "-"

        parsed_url = urlsplit(obj.url)

        if parsed_url.scheme not in ("http", "https") or not parsed_url.hostname:
            return "-"

        return format_html(
            '<a href="{}" target="_blank" rel="noopener noreferrer">{}</a>',
            obj.url,
            parsed_url.hostname,
        )

    def has_add_permission(self, request: HttpRequest) -> bool:
        """Disable manual test result creation."""

        return False

    def has_change_permission(
        self,
        request: HttpRequest,
        obj: TestResult | None = None,
    ) -> bool:
        """Disable test result modification."""

        return False

    class Media:
        css = {
            "all": ("automation/css/admin.css",),
        }

from django.core.management.base import BaseCommand

from automation.tests import run_tests


class Command(BaseCommand):
    help = "Run the Airbnb automation tests."

    def handle(self, *args: object, **options: object) -> None:
        run_tests()

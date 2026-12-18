"""One-time bootstrap of local demo data into an empty production database.

The production database starts empty. This command imports the exported
business data only when no users exist, so it is safe to run on every deploy.
"""

from __future__ import annotations

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.accounts.models import User
from apps.rooms.models import Room


class Command(BaseCommand):
    help = "Load bundled initial demo data into an empty database (skips when data exists)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--fixture",
            default="production_initial_data.json",
            help="Fixture name inside apps/core/fixtures (default: production_initial_data.json).",
        )
        parser.add_argument(
            "--force",
            action="store_true",
            help="Load even when users already exist (not recommended; may conflict).",
        )

    def handle(self, *args, **options):
        if User.objects.exists() and not options["force"]:
            self.stdout.write(self.style.SUCCESS("Initial data already present; skipping."))
            return

        fixture = options["fixture"]
        self.stdout.write(f"Loading initial data from {fixture} ...")
        with transaction.atomic():
            call_command("loaddata", fixture, verbosity=int(options.get("verbosity", 1)))
        self.stdout.write(
            self.style.SUCCESS(
                f"Initial data loaded: users={User.objects.count()}, "
                f"rooms={Room.objects.count()}"
            )
        )

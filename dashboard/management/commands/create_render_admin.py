import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Create the initial Render administrator when temporary environment variables are set."

    def handle(self, *args, **options):
        username = os.environ.get("DJANGO_ADMIN_USERNAME", "").strip()
        password = os.environ.get("DJANGO_ADMIN_PASSWORD", "")

        if not username or not password:
            self.stdout.write("Initial admin creation skipped: credentials are not configured.")
            return

        User = get_user_model()
        if User.objects.filter(username=username).exists():
            self.stdout.write(self.style.WARNING(
                f"User '{username}' already exists; no password or permissions were changed."
            ))
            return

        user = User.objects.create_superuser(
            username=username,
            email="",
            password=password,
        )
        self.stdout.write(self.style.SUCCESS(
            f"Initial administrator '{user.get_username()}' created."
        ))

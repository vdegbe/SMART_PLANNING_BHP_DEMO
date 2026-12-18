import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Create or explicitly reset the initial Render administrator."

    def handle(self, *args, **options):
        username = os.environ.get("DJANGO_ADMIN_USERNAME", "").strip()
        password = os.environ.get("DJANGO_ADMIN_PASSWORD", "")
        reset_existing = os.environ.get("DJANGO_ADMIN_RESET_PASSWORD", "") == "1"

        if not username or not password:
            self.stdout.write("Initial admin setup skipped: credentials are not configured.")
            return

        User = get_user_model()
        user = User.objects.filter(username=username).first()

        if user:
            if not reset_existing:
                self.stdout.write(self.style.WARNING(
                    f"User '{username}' already exists; no password or permissions were changed."
                ))
                return
            if not user.is_superuser:
                raise CommandError(
                    f"'{username}' exists but is not a superuser; refusing to change the account."
                )
            user.set_password(password)
            user.is_active = True
            user.save(update_fields=["password", "is_active"])
            self.stdout.write(self.style.SUCCESS(
                f"Password reset for existing administrator '{username}'."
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

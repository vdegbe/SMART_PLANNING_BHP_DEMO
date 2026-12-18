import os

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand

from dashboard.models import DepartmentReference, GeographicSector
from twimm_import.models import Technicien


class Command(BaseCommand):
    help = "Create the Chloé planning demo setup when explicitly enabled."

    DEPARTMENTS = {
        "94": "Val-de-Marne",
        "95": "Val-d'Oise",
        "93": "Seine-Saint-Denis",
        "92": "Hauts-de-Seine",
        "77": "Seine-et-Marne",
        "78": "Yvelines",
    }

    def handle(self, *args, **options):
        if os.environ.get("DJANGO_SEED_CHLOE", "") != "1":
            self.stdout.write("Chloe demo setup skipped: DJANGO_SEED_CHLOE is not enabled.")
            return

        User = get_user_model()
        chloe, created = User.objects.get_or_create(
            username="chloe",
            defaults={
                "first_name": "Chloé",
                "is_staff": False,
                "is_superuser": False,
                "is_active": True,
            },
        )
        if created:
            chloe.set_unusable_password()
            chloe.save(update_fields=["password"])

        chloe.first_name = "Chloé"
        chloe.is_active = True
        chloe.is_staff = False
        chloe.is_superuser = False
        chloe.save(update_fields=["first_name", "is_active", "is_staff", "is_superuser"])

        group, _ = Group.objects.get_or_create(name="Planificatrices")
        chloe.groups.add(group)

        for code, name in self.DEPARTMENTS.items():
            department, _ = DepartmentReference.objects.get_or_create(
                code=code,
                defaults={"name": name},
            )
            if department.name != name:
                department.name = name
                department.save(update_fields=["name"])

            GeographicSector.objects.get_or_create(
                department=department,
                name=f"Secteur {code}",
                defaults={
                    "planificatrice": chloe,
                    "description": f"Secteur de démonstration du département {code}.",
                    "active": True,
                },
            )
            sector = GeographicSector.objects.get(
                department=department,
                name=f"Secteur {code}",
            )
            if sector.planificatrice_id != chloe.id:
                sector.planificatrice = chloe
                sector.active = True
                sector.save(update_fields=["planificatrice", "active"])

        for name in ("tech1", "tech2"):
            technician, created = Technicien.objects.get_or_create(
                nom=name,
                defaults={"planificatrice": chloe, "actif": True},
            )
            changed = []
            if technician.planificatrice_id != chloe.id:
                technician.planificatrice = chloe
                changed.append("planificatrice")
            if not technician.actif:
                technician.actif = True
                changed.append("actif")

            # The automatic pre-planner currently reads these technician
            # text fields for department/sector eligibility.
            departments = "94, 95, 93, 92, 77, 78"
            sectors = "94, 95, 93, 92, 78, 77 NORD, 77 SUD"
            if technician.departements != departments:
                technician.departements = departments
                changed.append("departements")
            if technician.secteurs != sectors:
                technician.secteurs = sectors
                changed.append("secteurs")

            if changed:
                technician.save(update_fields=changed)

        self.stdout.write(self.style.SUCCESS(
            "Chloé is set as a Planificatrice; departments/sectors 94, 95, 93, 92, 77, 78 "
            "and technicians tech1, tech2 are linked."
        ))

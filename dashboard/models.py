from datetime import time

from django.conf import settings
from django.db import models


class PlanningSettings(models.Model):
    """Réglages globaux du moteur de planification. Une seule ligne (pk=1)."""
    workday_start = models.TimeField(default=time(8, 30))
    workday_end = models.TimeField(default=time(17, 30))
    lunch_start = models.TimeField(default=time(12, 0))
    lunch_end = models.TimeField(default=time(13, 0))
    min_bi_per_day = models.PositiveSmallIntegerField(default=5)
    max_bi_per_day = models.PositiveSmallIntegerField(default=6)
    include_saturday = models.BooleanField(default=False)
    prioritize_oldest = models.BooleanField(default=True)
    optimize_local_proximity = models.BooleanField(default=True)
    require_manual_approval = models.BooleanField(default=True)
    max_horizon_days = models.PositiveSmallIntegerField(default=20)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Paramètres de planification"
        verbose_name_plural = "Paramètres de planification"

    def __str__(self):
        return "Configuration SMART PLANNING BHP"

    @classmethod
    def current(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class InterventionTypeRule(models.Model):
    name = models.CharField(max_length=180, unique=True)
    default_duration_minutes = models.PositiveSmallIntegerField(default=60)
    passage_count = models.PositiveSmallIntegerField(default=1)
    delay_between_passages_days = models.PositiveSmallIntegerField(default=0)
    priority = models.PositiveSmallIntegerField(default=3)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["priority", "name"]
        verbose_name = "Règle de type d'intervention"
        verbose_name_plural = "Règles de types d'intervention"

    def __str__(self):
        return self.name


class DepartmentReference(models.Model):
    code = models.CharField(max_length=3, unique=True)
    name = models.CharField(max_length=120, blank=True)

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} - {self.name}" if self.name else self.code


class GeographicSector(models.Model):
    name = models.CharField(max_length=120)
    department = models.ForeignKey(DepartmentReference, on_delete=models.PROTECT, related_name="sectors")
    planificatrice = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="bhp_sectors"
    )
    description = models.TextField(blank=True)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["department__code", "name"]
        unique_together = [("department", "name")]

    def __str__(self):
        return f"{self.department.code} - {self.name}"


class CommuneReference(models.Model):
    name = models.CharField(max_length=150)
    postal_code = models.CharField(max_length=10, blank=True)
    department = models.ForeignKey(DepartmentReference, on_delete=models.PROTECT, related_name="communes")
    sector = models.ForeignKey(
        GeographicSector, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="communes"
    )

    class Meta:
        ordering = ["department__code", "name"]

    def __str__(self):
        return f"{self.name} ({self.postal_code})" if self.postal_code else self.name


class AbsenceReason(models.Model):
    name = models.CharField(max_length=120, unique=True)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class NonWorkingDay(models.Model):
    date = models.DateField(unique=True)
    label = models.CharField(max_length=150)

    class Meta:
        ordering = ["date"]

    def __str__(self):
        return f"{self.date:%d/%m/%Y} - {self.label}"


class PlannerReplacement(models.Model):
    absent_planner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="bhp_replacements_requested"
    )
    replacement_planner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="bhp_replacements_received"
    )
    start_date = models.DateField()
    end_date = models.DateField()
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-start_date"]

    def __str__(self):
        return f"{self.absent_planner} remplacée par {self.replacement_planner}"


class SettingsActionLog(models.Model):
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True
    )
    action = models.CharField(max_length=80)
    object_type = models.CharField(max_length=100, blank=True)
    details = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.action} - {self.created_at:%d/%m/%Y %H:%M}"

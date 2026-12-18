from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.db import transaction

from .models import (
    PlanningSettings, InterventionTypeRule, DepartmentReference,
    GeographicSector, CommuneReference, AbsenceReason, NonWorkingDay,
    PlannerReplacement,
)

User = get_user_model()


class PlanningSettingsForm(forms.ModelForm):
    class Meta:
        model = PlanningSettings
        fields = [
            "workday_start", "workday_end", "lunch_start", "lunch_end",
            "min_bi_per_day", "max_bi_per_day", "include_saturday",
            "prioritize_oldest", "optimize_local_proximity",
            "max_horizon_days",
        ]
        widgets = {
            field: forms.TimeInput(attrs={"type": "time"})
            for field in ("workday_start", "workday_end", "lunch_start", "lunch_end")
        }

    def clean(self):
        data = super().clean()
        start, end = data.get("workday_start"), data.get("workday_end")
        lunch_start, lunch_end = data.get("lunch_start"), data.get("lunch_end")
        if start and end and start >= end:
            self.add_error("workday_end", "L'heure de fin doit être après le début.")
        if lunch_start and lunch_end and lunch_start >= lunch_end:
            self.add_error("lunch_end", "La fin de pause doit être après son début.")
        if start and lunch_start and lunch_start < start:
            self.add_error("lunch_start", "La pause doit être dans la journée de travail.")
        if end and lunch_end and lunch_end > end:
            self.add_error("lunch_end", "La pause doit se terminer avant la fin de journée.")
        if data.get("max_bi_per_day", 0) < 1:
            self.add_error("max_bi_per_day", "Le maximum doit être au moins égal à 1.")
        if data.get("max_horizon_days", 0) < 1:
            self.add_error("max_horizon_days", "L'horizon doit être au moins égal à 1 jour.")
        if data.get("min_bi_per_day", 0) > data.get("max_bi_per_day", 0):
            self.add_error("max_bi_per_day", "Le maximum doit être supérieur ou égal au minimum.")
        return data


class InterventionTypeRuleForm(forms.ModelForm):
    class Meta:
        model = InterventionTypeRule
        fields = ["name", "default_duration_minutes", "passage_count",
                  "delay_between_passages_days", "priority", "active"]
        widgets = {"name": forms.TextInput(attrs={"placeholder": "Ex. Désinsectisation"})}

    def clean_passage_count(self):
        value = self.cleaned_data["passage_count"]
        if value not in (1, 2, 3):
            raise forms.ValidationError("Le nombre de passages doit être 1, 2 ou 3.")
        return value


class DepartmentReferenceForm(forms.ModelForm):
    class Meta:
        model = DepartmentReference
        fields = ["code", "name"]


class GeographicSectorForm(forms.ModelForm):
    class Meta:
        model = GeographicSector
        fields = ["department", "name", "planificatrice", "description", "active"]


class CommuneReferenceForm(forms.ModelForm):
    class Meta:
        model = CommuneReference
        fields = ["department", "name", "postal_code", "sector"]


class AbsenceReasonForm(forms.ModelForm):
    class Meta:
        model = AbsenceReason
        fields = ["name", "active"]


class NonWorkingDayForm(forms.ModelForm):
    class Meta:
        model = NonWorkingDay
        fields = ["date", "label"]
        widgets = {"date": forms.DateInput(attrs={"type": "date"})}


class AccountForm(forms.Form):
    username = forms.CharField(label="Identifiant", max_length=150)
    first_name = forms.CharField(label="Prénom", max_length=150, required=False)
    last_name = forms.CharField(label="Nom", max_length=150, required=False)
    email = forms.EmailField(label="Adresse e-mail", required=False)
    password = forms.CharField(label="Mot de passe provisoire", widget=forms.PasswordInput)
    role = forms.ChoiceField(
        label="Rôle",
        choices=(("Planificatrices", "Planificatrice"), ("Administrateurs", "Administrateur"))
    )

    def clean_username(self):
        username = self.cleaned_data["username"]
        if User.objects.filter(username=username).exists():
            raise forms.ValidationError("Cet identifiant existe déjà.")
        return username

    def clean_password(self):
        password = self.cleaned_data["password"]
        validate_password(password)
        return password

    @transaction.atomic
    def save(self):
        data = self.cleaned_data
        user = User.objects.create_user(
            username=data["username"], password=data["password"],
            first_name=data["first_name"], last_name=data["last_name"],
            email=data["email"],
        )
        group_name = data["role"]
        group, _ = Group.objects.get_or_create(name=group_name)
        user.groups.add(group)
        if group_name == "Administrateurs":
            user.is_staff = True
            user.save(update_fields=["is_staff"])
        return user


class PlannerReplacementForm(forms.ModelForm):
    class Meta:
        model = PlannerReplacement
        fields = ["absent_planner", "replacement_planner", "start_date", "end_date", "active"]
        widgets = {
            "start_date": forms.DateInput(attrs={"type": "date"}),
            "end_date": forms.DateInput(attrs={"type": "date"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        planners = User.objects.filter(groups__name="Planificatrices").distinct()
        self.fields["absent_planner"].queryset = planners
        self.fields["replacement_planner"].queryset = planners

    def clean(self):
        data = super().clean()
        if data.get("absent_planner") == data.get("replacement_planner"):
            self.add_error("replacement_planner", "La remplaçante doit être une autre personne.")
        if data.get("start_date") and data.get("end_date") and data["end_date"] < data["start_date"]:
            self.add_error("end_date", "La date de fin doit être après la date de début.")
        return data

from django import forms
from django.contrib.auth.models import User

from .models import Intervention, Technicien


class AffectationBIForm(forms.Form):

    planificatrice = forms.ModelChoiceField(
        label="Planificatrice responsable",
        queryset=User.objects.none(),
        widget=forms.Select(attrs={"class": "form-control"})
    )

    technicien = forms.ModelChoiceField(
        label="Technicien",
        queryset=Technicien.objects.none(),
        widget=forms.Select(attrs={"class": "form-control"})
    )

    intervention = forms.ModelChoiceField(
        label="Intervention BI",
        queryset=Intervention.objects.none(),
        widget=forms.Select(attrs={"class": "form-control"})
    )

    date_prevue = forms.DateField(
        label="Date prévue",
        widget=forms.DateInput(attrs={
            "type": "date",
            "class": "form-control"
        })
    )

    heure_debut = forms.TimeField(
        label="Heure de début",
        widget=forms.TimeInput(attrs={
            "type": "time",
            "class": "form-control"
        })
    )

    numero_passage = forms.IntegerField(
        label="Numéro de passage",
        min_value=1,
        initial=1,
        widget=forms.NumberInput(attrs={
            "class": "form-control",
            "min": "1"
        })
    )

    commentaire = forms.CharField(
        label="Commentaire",
        required=False,
        widget=forms.Textarea(attrs={
            "class": "form-control",
            "rows": 3
        })
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["planificatrice"].queryset = User.objects.filter(
            is_active=True,
            techniciens__actif=True
        ).distinct().order_by("first_name", "username")

        self.fields["technicien"].queryset = Technicien.objects.filter(
            actif=True
        ).select_related("planificatrice").order_by("nom")

        self.fields["intervention"].queryset = Intervention.objects.filter(
            statut_interne="A_PLANIFIER"
        ).order_by("date_creation")

from django import forms
from twimm_import.models import Technicien


class ReporterPassageForm(forms.Form):

    technicien = forms.ModelChoiceField(
        label="Nouveau technicien",
        queryset=Technicien.objects.none(),
        widget=forms.Select(attrs={"class": "form-control"})
    )

    date_prevue = forms.DateField(
        label="Nouvelle date",
        widget=forms.DateInput(attrs={
            "type": "date",
            "class": "form-control"
        })
    )

    heure_debut = forms.TimeField(
        label="Nouvelle heure de début",
        widget=forms.TimeInput(attrs={
            "type": "time",
            "class": "form-control"
        })
    )

    commentaire = forms.CharField(
        label="Motif du report",
        required=False,
        widget=forms.Textarea(attrs={
            "class": "form-control",
            "rows": 3,
            "placeholder": "Indiquer la raison du report..."
        })
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["technicien"].queryset = (
            Technicien.objects.filter(actif=True)
            .select_related("planificatrice")
            .order_by("nom")
        )

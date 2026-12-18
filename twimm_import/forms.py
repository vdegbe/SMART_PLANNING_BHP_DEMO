
from django import forms
from .models import Technicien


class TwimmImportForm(forms.Form):
    fichier = forms.FileField(
        label="Sélectionner un fichier Excel ou CSV",
        help_text="Formats acceptés : .xlsx et .csv"
    )

    def clean_fichier(self):
        fichier = self.cleaned_data['fichier']
        extensions = ('.xlsx', '.csv')

        if not fichier.name.lower().endswith(extensions):
            raise forms.ValidationError(
                "Format non accepté. Choisissez un fichier Excel ou CSV."
            )

        return fichier


class TechnicienForm(forms.ModelForm):

    class Meta:
        model = Technicien

        fields = [
            'nom',
            'telephone',
            'planificatrice',
            'departements',
            'secteurs',
            'jours_travail',
            'actif',
        ]

        labels = {
            'nom': 'Nom du technicien',
            'telephone': 'Téléphone',
            'planificatrice': 'Planificatrice responsable',
            'departements': 'Départements attribués',
            'secteurs': 'Secteurs géographiques',
            'jours_travail': 'Jours de travail',
            'actif': 'Technicien actif',
        }

        widgets = {
            'nom': forms.TextInput(attrs={'class': 'form-control'}),
            'telephone': forms.TextInput(attrs={'class': 'form-control'}),
            'planificatrice': forms.Select(attrs={'class': 'form-control'}),
            'departements': forms.TextInput(attrs={'class': 'form-control'}),
            'secteurs': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3
            }),
            'jours_travail': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2
            }),
            'actif': forms.CheckboxInput(attrs={
                'class': 'form-check-input'
            }),
        }

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

        if user is not None and not user.is_superuser:
            self.fields.pop('planificatrice')

    def save(self, commit=True):
        technicien = super().save(commit=False)

        if self.user is not None and not self.user.is_superuser:
            if not technicien.pk:
                technicien.planificatrice = self.user

        if commit:
            technicien.save()
            self.save_m2m()

        return technicien


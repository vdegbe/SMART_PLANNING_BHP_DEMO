
from django.db import models


class ImportHistory(models.Model):
    filename = models.CharField(max_length=255)
    imported_at = models.DateTimeField(auto_now_add=True)
    total_rows = models.PositiveIntegerField(default=0)
    new_rows = models.PositiveIntegerField(default=0)
    updated_rows = models.PositiveIntegerField(default=0)
    duplicate_rows = models.PositiveIntegerField(default=0)
    error_rows = models.PositiveIntegerField(default=0)

    def __str__(self):
        return self.filename


class Intervention(models.Model):

    # Identifiant Twimm unique
    numero_twimm = models.CharField(max_length=50, unique=True)

    # Informations originales provenant de Twimm
    date_creation = models.CharField(max_length=100, blank=True)
    type_intervention = models.CharField(max_length=255, blank=True)
    client = models.TextField(blank=True)
    adresse = models.TextField(blank=True)
    code_postal = models.CharField(max_length=20, blank=True)
    ville = models.CharField(max_length=150, blank=True)

    telephone_gardien = models.TextField(blank=True)
    telephone_locataire = models.TextField(blank=True)

    contraintes = models.TextField(blank=True)
    objet = models.TextField(blank=True)
    duree_prevue = models.CharField(max_length=50, blank=True)
    statut_twimm = models.CharField(max_length=100, blank=True)
    classification = models.CharField(max_length=30, blank=True)

    # Statut interne SMART PLANNING BHP
    STATUTS_INTERNES = [
        ('A_PLANIFIER', 'À planifier'),
        ('ATTENTE_APPEL', 'En attente d’appel locataire'),
        ('RDV_CONFIRMATION', 'Rendez-vous à confirmer'),
        ('PLANIFIE', 'Planifié'),
        ('EN_COURS', 'En cours'),
        ('TERMINE', 'Terminé'),
        ('BLOQUE', 'Bloqué'),
    ]

    statut_interne = models.CharField(
        max_length=30,
        choices=STATUTS_INTERNES,
        default='A_PLANIFIER',
        db_index=True,
    )

    # Corrections internes : les données Twimm originales restent intactes
    telephone_gardien_corrige = models.TextField(blank=True)
    telephone_locataire_corrige = models.TextField(blank=True)
    adresse_corrigee = models.TextField(blank=True)
    duree_corrigee = models.CharField(max_length=50, blank=True)
    notes_internes = models.TextField(blank=True)

    # Dates de suivi
    date_import = models.DateTimeField(auto_now_add=True)
    derniere_mise_a_jour = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"BI {self.numero_twimm}"


class AppelLocataire(models.Model):

    RESULTATS_APPEL = [
        ('A_APPELER', 'À appeler'),
        ('JOINT', 'Locataire joint'),
        ('ABSENT', 'Pas de réponse'),
        ('INDISPONIBLE', 'Locataire indisponible'),
        ('NUMERO_INCORRECT', 'Numéro incorrect'),
        ('RDV_PROPOSE', 'Rendez-vous proposé'),
        ('RDV_CONFIRME', 'Rendez-vous confirmé'),
        ('REFUS', 'Locataire refuse le rendez-vous'),
    ]

    intervention = models.ForeignKey(
        Intervention,
        on_delete=models.CASCADE,
        related_name='historique_appels'
    )

    date_appel = models.DateTimeField(auto_now_add=True)

    resultat = models.CharField(
        max_length=30,
        choices=RESULTATS_APPEL,
        default='A_APPELER'
    )

    commentaire = models.TextField(blank=True)

    rendezvous_propose = models.DateTimeField(
        null=True,
        blank=True
    )

    rendezvous_confirme = models.BooleanField(default=False)

    def __str__(self):
        return f"Appel - BI {self.intervention.numero_twimm} - {self.date_appel}"


class Competence(models.Model):
    nom = models.CharField(max_length=150, unique=True)
    description = models.TextField(blank=True)
    actif = models.BooleanField(default=True)
    date_creation = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nom"]

    def __str__(self):
        return self.nom


class Technicien(models.Model):
    nom = models.CharField(max_length=150)
    telephone = models.CharField(max_length=30, blank=True)

    planificatrice = models.ForeignKey(
        'auth.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='techniciens'
    )

    departements = models.CharField(max_length=255, blank=True)
    secteurs = models.TextField(blank=True)

    jours_travail = models.JSONField(default=list, blank=True)

    competences = models.ManyToManyField(
        "Competence",
        blank=True,
        related_name="techniciens"
    )

    competences_confirmees = models.BooleanField(default=False)

    actif = models.BooleanField(default=True)

    date_creation = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.nom

class PassagePlanifie(models.Model):

    STATUTS = [
        ('BROUILLON', 'Brouillon'),
        ('PROPOSE', 'Proposé'),
        ('VALIDE', 'Validé'),
        ('REALISE', 'Réalisé'),
        ('REPORTE', 'Reporté'),
        ('ANNULE', 'Annulé'),
    ]

    intervention = models.ForeignKey(
        Intervention,
        on_delete=models.CASCADE,
        related_name='passages_planifies'
    )

    technicien = models.ForeignKey(
        Technicien,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='passages_planifies'
    )

    date_prevue = models.DateField()
    heure_debut = models.TimeField()
    heure_fin = models.TimeField()

    numero_passage = models.PositiveIntegerField(default=1)
    ordre_jour = models.PositiveIntegerField(default=1)

    statut = models.CharField(
        max_length=20,
        choices=STATUTS,
        default='BROUILLON'
    )

    commentaire = models.TextField(blank=True)

    date_creation = models.DateTimeField(auto_now_add=True)
    derniere_mise_a_jour = models.DateTimeField(auto_now=True)

    def __str__(self):
        return (
            f"BI {self.intervention.numero_twimm} - "
            f"Passage {self.numero_passage}"
        )

    class Meta:
        ordering = ['date_prevue', 'ordre_jour', 'heure_debut']



class HistoriqueModification(models.Model):

    passage = models.ForeignKey(
        'PassagePlanifie',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='historique_modifications'
    )

    intervention = models.ForeignKey(
        'Intervention',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='historique_modifications'
    )

    numero_bi = models.CharField(max_length=50, blank=True)

    planificatrice_concernee = models.ForeignKey(
        'auth.User',
        on_delete=models.SET_NULL,
        null=True,
        related_name='historique_planning_concerne'
    )

    auteur = models.ForeignKey(
        'auth.User',
        on_delete=models.SET_NULL,
        null=True,
        related_name='modifications_effectuees'
    )

    type_modification = models.CharField(max_length=100)

    anciennes_valeurs = models.JSONField(default=dict, blank=True)

    nouvelles_valeurs = models.JSONField(default=dict, blank=True)

    details = models.TextField(blank=True)

    date_modification = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date_modification']
        verbose_name = "Historique de modification"
        verbose_name_plural = "Historiques des modifications"

    def __str__(self):
        return f"BI {self.numero_bi} - {self.type_modification}"

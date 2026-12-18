from django.contrib import admin
from .models import ImportHistory, Technicien, PassagePlanifie


@admin.register(ImportHistory)
class ImportHistoryAdmin(admin.ModelAdmin):
    list_display = (
        'filename',
        'imported_at',
        'total_rows',
        'new_rows',
        'updated_rows',
        'duplicate_rows',
        'error_rows',
    )
    list_filter = ('imported_at',)
    search_fields = ('filename',)
    readonly_fields = ('imported_at',)


@admin.register(Technicien)
class TechnicienAdmin(admin.ModelAdmin):
    list_display = (
        'nom',
        'telephone',
        'planificatrice',
        'departements',
        'actif',
    )

    list_filter = (
        'actif',
        'planificatrice',
    )

    search_fields = (
        'nom',
        'telephone',
        'departements',
        'secteurs',
    )

    list_editable = ('actif',)


@admin.register(PassagePlanifie)
class PassagePlanifieAdmin(admin.ModelAdmin):
    list_display = (
        'intervention',
        'technicien',
        'date_prevue',
        'heure_debut',
        'heure_fin',
        'numero_passage',
        'ordre_jour',
        'statut',
    )

    list_filter = (
        'date_prevue',
        'statut',
        'technicien',
    )

    search_fields = (
        'intervention__numero_twimm',
        'intervention__client',
        'technicien__nom',
    )

    list_editable = (
        'ordre_jour',
        'statut',
    )

    readonly_fields = (
        'date_creation',
        'derniere_mise_a_jour',
    )

    date_hierarchy = 'date_prevue'

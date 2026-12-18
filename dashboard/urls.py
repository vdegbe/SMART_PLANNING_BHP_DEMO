from django.urls import path
from . import views
from . import technicien_views
from . import automatic_views
from . import admin_views
from . import settings_views
urlpatterns = [
    path('administration/parametres/', settings_views.settings_home, name='admin_parametres'),
    path('administration/parametres/comptes/', settings_views.settings_accounts, name='settings_accounts'),
    path('administration/parametres/comptes/<int:pk>/basculer/', settings_views.settings_toggle_user, name='settings_toggle_user'),
    path('administration/parametres/regles/', settings_views.settings_rules, name='settings_rules'),
    path('administration/parametres/regles/<int:pk>/supprimer/', settings_views.settings_delete_rule, name='settings_delete_rule'),
    path('administration/parametres/referentiels/', settings_views.settings_references, name='settings_references'),
    path('administration/parametres/referentiels/<str:kind>/<int:pk>/supprimer/', settings_views.settings_delete_reference, name='settings_delete_reference'),
    path('administration/parametres/moteur/', settings_views.settings_engine, name='settings_engine'),
    path('administration/parametres/import-export/', settings_views.settings_import_export, name='settings_import_export'),
    path('administration/parametres/export/interventions.csv', settings_views.export_interventions_csv, name='settings_export_interventions'),
    path('administration/parametres/export/planning.csv', settings_views.export_passages_csv, name='settings_export_passages'),

    path('administration/planificatrices/', admin_views.liste_planificatrices, name='admin_planificatrices'),
    path('administration/secteurs-zones/', admin_views.secteurs_zones, name='admin_secteurs_zones'),
    path(
    'administration/statistiques/',
    admin_views.statistiques,
    name='admin_statistiques'
),
path(
    'administration/historique-imports/',
    admin_views.historique_imports,
    name='admin_historique_imports'
),
    path('', views.home, name='home'),
    path('interventions/', views.liste_interventions, name='liste_interventions'),
    path(
        'interventions/<int:pk>/modifier-statut/',
        views.modifier_statut,
        name='modifier_statut'
    ),
    path('planning/', views.planning_hebdomadaire, name='planning'),
    path('planning/passage/<int:pk>/modifier/', views.modifier_passage_planning, name='modifier_passage_planning'),
    path('planning/automatique/', automatic_views.moteur_automatique, name='moteur_automatique'),
    path('planning/affecter/', views.affecter_bi, name='affecter_bi'),
    path(
        'planning/proposition/<int:pk>/',
        views.gerer_proposition,
        name='gerer_proposition'
    ),
    path(
        'planning/report/<int:pk>/',
        views.reporter_passage,
        name='reporter_passage'
    ),

    # Gestion des techniciens (administrateur uniquement)
    path(
        'techniciens/',
        technicien_views.liste_techniciens,
        name='liste_techniciens'
    ),
    path(
        'techniciens/ajouter/',
        technicien_views.ajouter_technicien,
        name='ajouter_technicien'
    ),
    path(
        'techniciens/<int:pk>/modifier/',
        technicien_views.modifier_technicien,
        name='modifier_technicien'
    ),

    # Historique des modifications
    path(
        'historique/',
        views.historique_modifications,
        name='historique_modifications'
    ),
]



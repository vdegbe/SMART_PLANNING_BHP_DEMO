SMART PLANNING BHP — CORRECTION INTERFACE PLANNING
==================================================

Modifications apportées :
- Clic sur une carte BI : ouverture d'une fenêtre de détails.
- Formulaire de déplacement : choix du technicien, de la date et de l'heure.
- Glisser-déposer des passages proposés ou validés dans le planning.
- Contrôles métier réutilisant planning_services.py :
  horaires 08h30-17h30, pause 12h-13h, jours travaillés,
  jours fériés et conflits de créneaux.
- Un déplacement crée une NOUVELLE proposition au statut PROPOSE.
  L'ancien passage est conservé avec le statut REPORTE.
- Historique des anciennes et nouvelles valeurs.
- Aucune confirmation automatique n'est envoyée à TWIMM.

INSTALLATION DE CETTE VERSION
1. Arrêter le serveur Django (CTRL+C).
2. Faire une copie de sauvegarde de db.sqlite3.
3. Décompresser cette archive dans un nouveau dossier.
4. Si tu remplaces des fichiers dans ton dossier existant, remplace uniquement :
   - dashboard/templates/dashboard/planning.html
   - dashboard/views.py
   - dashboard/urls.py
   La base db.sqlite3 ne doit PAS être remplacée.
5. Depuis le dossier contenant manage.py, lancer :
   python manage.py check
6. Si le contrôle est correct :
   python manage.py runserver
7. Ouvrir http://127.0.0.1:8000/planning/

IMPORTANT
- Les déplacements sont réservés aux passages PROPOSE ou VALIDE.
- Un déplacement crée une proposition à valider ; il ne valide pas
  automatiquement le nouveau créneau.
- Le serveur local doit être redémarré après remplacement des fichiers.
- Tester d'abord avec des données fictives.

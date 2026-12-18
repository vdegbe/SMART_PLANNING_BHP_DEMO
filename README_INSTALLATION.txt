SMART PLANNING BHP — VERSION DE TRAVAIL
======================================

PRÉREQUIS
- Windows 10/11
- Python 3.13 ou version compatible avec Django 6.1
- Connexion Internet uniquement pour installer les dépendances

INSTALLATION
1. Décompresser le ZIP dans un dossier simple, par exemple C:\SMART_PLANNING_BHP.
2. Ouvrir PowerShell dans ce dossier (celui qui contient manage.py).
3. Créer l'environnement : python -m venv venv
4. Activer : .\venv\Scripts\Activate.ps1
   Si PowerShell bloque le script : Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   puis relancer l'activation.
5. Installer : python -m pip install -r requirements.txt
6. Initialiser : python manage.py migrate
7. Créer le compte administrateur local : python manage.py createsuperuser
8. Démarrer : python manage.py runserver
9. Ouvrir http://127.0.0.1:8000/

TESTS
- Lancer : python manage.py check
- Lancer : python manage.py test

IMPORTANT — ÉTAT DE CETTE VERSION
Cette version est une base applicative améliorée, destinée aux essais locaux.
Elle n'est PAS une version de production et ne doit pas être déployée telle quelle.
Le moteur crée uniquement des propositions ; aucune confirmation n'est envoyée à TWIMM.
Le moteur ignore les BI dont le secteur ne correspond pas clairement aux secteurs
renseignés sur le technicien. Les champs de compétences ne sont plus utilisés.
Les jours fériés nationaux métropolitains sont exclus du calcul des créneaux.

FONCTIONS QUI RESTENT À FINALISER AVANT UNE MISE EN SERVICE BHP
- Gestion complète des rôles Super Administrateur / Administrateur / Planificatrice
  et cloisonnement strict des données entre équipes.
- Import TWIMM avec aperçu comparatif et validation sélective des modifications.
- Réorganisation automatique après refus, gestion des BI acceptées/verrouillées,
  remplacements, absences et demandes d'assistance entre planificatrices.
- Calcul réel des temps de trajet via un fournisseur cartographique configuré.
- Passages multiples et délais métier, à paramétrer à partir des règles BHP.
- Centre de notifications, sauvegardes/restaurations versionnées et exports finalisés.
- Sécurité de production : HTTPS, clé secrète dédiée, base de données serveur,
  configuration SMTP/OTP, politique de sauvegarde et audit de sécurité.

NE PAS UTILISER DE DONNÉES RÉELLES DE LOCATAIRES POUR LES PREMIERS ESSAIS.
Créer une copie de sauvegarde de db.sqlite3 avant toute manipulation.

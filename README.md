# SMART PLANNING BHP

Application Django de préplanification et de gestion des interventions, conçue autour des exports TWIMM.

> **Version de démonstration / développement.** Ce dépôt est destiné à l'examen du code et aux tests techniques. Il ne doit pas être utilisé en production ni avec des données réelles de locataires ou de collaborateurs.

## Fonctionnalités présentes

- Import et suivi des interventions issues des exports TWIMM.
- Gestion des techniciens, des planificatrices et des secteurs.
- Planning des passages et historique des modifications.
- Paramètres de planification et données de référence.
- Outils de proposition automatique de planning et de routage (selon configuration).

Certaines évolutions restent en cours. Les règles de planification et les permissions doivent être testées avant tout usage opérationnel.

## Installation locale

Prérequis : Python 3.12 ou version compatible avec les dépendances du projet.

```bash
python -m venv .venv
# Windows PowerShell
.venv\\Scripts\\Activate.ps1
# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt
```

Copier `.env.example` vers `.env`, puis renseigner une clé Django locale aléatoire. Ne jamais publier `.env`.

```bash
python manage.py migrate
python manage.py runserver
```

Ouvrir http://127.0.0.1:8000/.

## Sécurité et données

- Ne jamais ajouter `.env`, une clé API, une base SQLite, un export TWIMM ou un fichier contenant des données personnelles.
- Utiliser exclusivement des données fictives pour les démonstrations.
- Ne pas réutiliser les identifiants de l'environnement de travail.
- Pour un déploiement Internet, configurer `DEBUG=False`, une `SECRET_KEY` propre à l'environnement, `ALLOWED_HOSTS`, HTTPS, une base PostgreSQL et les paramètres de sécurité Django. Le déploiement public n'est pas encore certifié.

## Licence

Aucune licence open source n'est accordée pour le moment. Tous droits réservés, sauf accord écrit contraire.

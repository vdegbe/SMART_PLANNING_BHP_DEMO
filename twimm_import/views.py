
import re
import io
import pandas as pd

from django.shortcuts import render, redirect
from django.db import transaction
from django.utils import timezone
from django.contrib.auth.decorators import login_required

from .forms import TwimmImportForm
from .models import Intervention, ImportHistory


def extraire_telephones(texte):
    if pd.isna(texte):
        return []

    texte = str(texte)

    motif = r'(?<!\d)(?:\+33[\s.-]?|0)[1-9](?:[\s.-]?\d{2}){4}(?!\d)'
    numeros = re.findall(motif, texte)

    numeros = [
        re.sub(r'[\s.-]', '', numero)
        for numero in numeros
    ]

    numeros = list(dict.fromkeys(numeros))

    return sorted(
        numeros,
        key=lambda numero: (
            not numero.startswith(('06', '07')),
            numero
        )
    )


def valeur_texte(valeur):
    if pd.isna(valeur):
        return ''
    return str(valeur).strip()


def lire_fichier(fichier):
    nom = fichier.name.lower()

    if nom.endswith('.csv'):
        contenu = fichier.read().decode('utf-8-sig')
        return pd.read_csv(
            io.StringIO(contenu),
            sep=';',
            engine='python'
        )

    if nom.endswith('.xlsx'):
        return pd.read_excel(fichier, engine='openpyxl')

    raise ValueError("Format non pris en charge. Utilisez un fichier CSV ou XLSX.")


@login_required
def import_twimm(request):
    resultat = None
    erreur = None
    message_succes = None

    # ÉTAPE 1 : CONFIRMATION ET ENREGISTREMENT
    if request.method == 'POST' and request.POST.get('action') == 'confirmer':

        lignes = request.session.get('twimm_lignes_a_enregistrer')
        nom_fichier = request.session.get('twimm_nom_fichier')

        if not lignes:
            erreur = "Aucune analyse en attente. Veuillez importer à nouveau le fichier."
            form = TwimmImportForm()

        else:
            nouveaux = 0
            mis_a_jour = 0
            doublons = 0

            try:
                with transaction.atomic():

                    numeros_vus = set()

                    for ligne in lignes:
                        numero = ligne['numero_twimm'].strip()

                        if not numero:
                            doublons += 1
                            continue

                        # Évite les doublons présents dans le même fichier
                        if numero in numeros_vus:
                            doublons += 1
                            continue

                        numeros_vus.add(numero)

                        intervention = Intervention.objects.filter(
                            numero_twimm=numero
                        ).first()

                        champs_twimm = {
                            'date_creation': ligne['date_creation'],
                            'type_intervention': ligne['type_intervention'],
                            'client': ligne['client'],
                            'adresse': ligne['adresse'],
                            'code_postal': ligne['code_postal'],
                            'ville': ligne['ville'],
                            'telephone_gardien': ligne['telephone_gardien'],
                            'telephone_locataire': ligne['telephone_locataire'],
                            'contraintes': ligne['contraintes'],
                            'objet': ligne['objet'],
                            'duree_prevue': ligne['duree_prevue'],
                            'statut_twimm': ligne['statut_twimm'],
                            'classification': ligne['classification'],
                        }

                        if intervention is None:
                            Intervention.objects.create(
                                numero_twimm=numero,
                                **champs_twimm
                            )
                            nouveaux += 1

                        else:
                            # Mise à jour des seules données venant de Twimm.
                            # Les futurs champs internes de planification
                            # ne seront pas écrasés.
                            for champ, valeur in champs_twimm.items():
                                setattr(intervention, champ, valeur)

                            intervention.save()
                            mis_a_jour += 1

                    ImportHistory.objects.create(
                        filename=nom_fichier,
                        total_rows=len(lignes),
                        new_rows=nouveaux,
                        updated_rows=mis_a_jour,
                        duplicate_rows=doublons,
                        error_rows=0,
                    )

                request.session.pop('twimm_lignes_a_enregistrer', None)
                request.session.pop('twimm_nom_fichier', None)

                message_succes = (
                    f"Import terminé : {nouveaux} nouveaux BI, "
                    f"{mis_a_jour} BI mis à jour et "
                    f"{doublons} doublons ignorés."
                )

            except Exception as e:
                erreur = f"Erreur pendant l'enregistrement : {e}"

            form = TwimmImportForm()

    # ÉTAPE 2 : ANALYSE DU FICHIER
    elif request.method == 'POST':

        form = TwimmImportForm(request.POST, request.FILES)

        if form.is_valid():
            fichier = form.cleaned_data['fichier']

            try:
                df = lire_fichier(fichier)

                # Répare certains noms de colonnes mal encodés
                colonnes_corrigees = {}

                for colonne in df.columns:
                    nom = str(colonne)

                    try:
                        nom_repare = nom.encode('latin1').decode('utf-8')
                        if '�' not in nom_repare:
                            nom = nom_repare
                    except (UnicodeEncodeError, UnicodeDecodeError):
                        pass

                    colonnes_corrigees[colonne] = nom.strip()

                df = df.rename(columns=colonnes_corrigees)

                colonnes_requises = [
                    'Contraintes',
                    'Type',
                    'Statut',
                    'N° twimm',
                    'Ville',
                    'Date enregistrement',
                    'Client',
                    'Adresse Site',
                    'CP Site',
                    'Tel client',
                    'Temps total planifié',
                    'Objet',
                ]

                colonnes_absentes = [
                    col for col in colonnes_requises
                    if col not in df.columns
                ]

                if colonnes_absentes:
                    raise ValueError(
                        "Colonnes manquantes : "
                        + ', '.join(colonnes_absentes)
                    )

                contraintes = df['Contraintes'].fillna('').astype(str)
                types = df['Type'].fillna('').astype(str)

                statuts = (
                    df['Statut']
                    .fillna('')
                    .astype(str)
                    .str.strip()
                    .str.casefold()
                )

                vacant_contraintes = contraintes.str.contains(
                    r'\b(?:LOGT\s+)?VACANT\b',
                    case=False,
                    regex=True
                )

                vacant_relocation = types.str.contains(
                    r'VISITE\s+DE\s+RELOCATION',
                    case=False,
                    regex=True
                )

                masque_vacant = vacant_contraintes | vacant_relocation

                masque_bloque = statuts.isin([
                    'en suspens',
                    "impossible d'intervenir",
                    'impossible d’intervenir',
                ])

                masque_non_planifie = statuts.eq('non planifié')

                colonnes_tableau = [
                    'N° twimm',
                    'Date enregistrement',
                    'Type',
                    'Client',
                    'Adresse Site',
                    'CP Site',
                    'Ville',
                    'Tel client',
                    'Contraintes',
                    'Temps total planifié',
                    'Statut',
                ]

                tableau = df[colonnes_tableau].copy().fillna('')

                tableau['Classification'] = [
                    'VACANT' if vacant else 'NON VACANT'
                    for vacant in masque_vacant
                ]

                tableau['telephone_gardien'] = df['Contraintes'].apply(
                    extraire_telephones
                ).apply(
                    lambda numeros: ' / '.join(numeros) if numeros else ''
                )

                tableau['telephone_locataire'] = df['Objet'].apply(
                    extraire_telephones
                ).apply(
                    lambda numeros: ' / '.join(numeros) if numeros else ''
                )

                tableau = tableau.rename(columns={
                    'N° twimm': 'numero',
                    'Date enregistrement': 'date_creation',
                    'Type': 'type',
                    'Client': 'client',
                    'Adresse Site': 'adresse',
                    'CP Site': 'code_postal',
                    'Ville': 'ville',
                    'Tel client': 'telephone',
                    'Contraintes': 'contraintes',
                    'Temps total planifié': 'duree',
                    'Statut': 'statut',
                    'Classification': 'classification',
                })

                lignes_a_enregistrer = []

                for index, ligne in tableau.iterrows():
                    numero = valeur_texte(ligne['numero'])

                    if not numero:
                        continue

                    lignes_a_enregistrer.append({
                        'numero_twimm': numero,
                        'date_creation': valeur_texte(ligne['date_creation']),
                        'type_intervention': valeur_texte(ligne['type']),
                        'client': valeur_texte(ligne['client']),
                        'adresse': valeur_texte(ligne['adresse']),
                        'code_postal': valeur_texte(ligne['code_postal']),
                        'ville': valeur_texte(ligne['ville']),
                        'telephone_gardien': valeur_texte(ligne['telephone_gardien']),
                        'telephone_locataire': valeur_texte(ligne['telephone_locataire']),
                        'contraintes': valeur_texte(ligne['contraintes']),
                        'objet': valeur_texte(df.iloc[index]['Objet']),
                        'duree_prevue': valeur_texte(ligne['duree']),
                        'statut_twimm': valeur_texte(ligne['statut']),
                        'classification': valeur_texte(ligne['classification']),
                    })

                # Les données sont conservées en session jusqu'à confirmation
                request.session['twimm_lignes_a_enregistrer'] = lignes_a_enregistrer
                request.session['twimm_nom_fichier'] = fichier.name

                bi_bloques = (
                    df.loc[
                        masque_bloque,
                        ['N° twimm', 'Type', 'Statut', 'Ville']
                    ]
                    .rename(columns={
                        'N° twimm': 'numero',
                        'Type': 'type',
                        'Statut': 'statut',
                        'Ville': 'ville',
                    })
                    .fillna('')
                    .to_dict(orient='records')
                )

                resultat = {
                    'nom': fichier.name,
                    'total': len(df),
                    'vacants': int(masque_vacant.sum()),
                    'non_vacants': int((~masque_vacant).sum()),
                    'bloques': int(masque_bloque.sum()),
                    'non_planifies': int(masque_non_planifie.sum()),
                    'bi_bloques': bi_bloques,
                    'tableau_interventions': tableau.to_dict(
                        orient='records'
                    ),
                    'colonnes': list(df.columns),
                    'apercu': df.head(5).fillna('').to_dict(
                        orient='records'
                    ),
                    'a_confirmer': len(lignes_a_enregistrer),
                }

            except Exception as e:
                erreur = f"Impossible de lire le fichier : {e}"

    else:
        form = TwimmImportForm()

    return render(request, 'twimm_import/import.html', {
        'form': form,
        'resultat': resultat,
        'erreur': erreur,
        'message_succes': message_succes,
    })

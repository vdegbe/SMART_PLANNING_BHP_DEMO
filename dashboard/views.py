
from datetime import date, datetime, timedelta, time

from django.shortcuts import render, redirect, get_object_or_404
from django.db.models import Q
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.utils.dateparse import parse_date, parse_time
from django.contrib import messages
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.utils import timezone

from twimm_import.models import (
    Intervention,
    Technicien,
    PassagePlanifie,
    HistoriqueModification,
    ImportHistory,
)


@login_required
def home(request):
    total_interventions = Intervention.objects.count()

    interventions_planifiees = Intervention.objects.filter(
        statut_interne='PLANIFIE'
    ).count()

    interventions_en_attente = Intervention.objects.filter(
        statut_interne__in=[
            'A_PLANIFIER',
            'ATTENTE_APPEL',
            'RDV_CONFIRMATION'
        ]
    ).count()

    interventions_bloquees = Intervention.objects.filter(
        statut_interne='BLOQUE'
    ).count()

    interventions_terminees = Intervention.objects.filter(
        statut_interne='TERMINE'
    ).count()

    derniers_imports = ImportHistory.objects.order_by(
        '-imported_at'
    )[:5]

    dernieres_interventions = Intervention.objects.order_by(
        '-date_import'
    )[:5]

    context = {
        'total_interventions': total_interventions,
        'interventions_planifiees': interventions_planifiees,
        'interventions_en_attente': interventions_en_attente,
        'interventions_bloquees': interventions_bloquees,
        'interventions_terminees': interventions_terminees,
        'derniers_imports': derniers_imports,
        'dernieres_interventions': dernieres_interventions,
    }

    return render(request, 'dashboard/home.html', context)

@login_required
def liste_interventions(request):
    interventions = Intervention.objects.all().order_by('date_creation')

    recherche = request.GET.get('q', '').strip()
    classification = request.GET.get('classification', '').strip()
    statut = request.GET.get('statut', '').strip()

    if recherche:
        interventions = interventions.filter(
            Q(numero_twimm__icontains=recherche)
            | Q(client__icontains=recherche)
            | Q(adresse__icontains=recherche)
            | Q(ville__icontains=recherche)
            | Q(type_intervention__icontains=recherche)
        )

    if classification:
        interventions = interventions.filter(
            classification__iexact=classification
        )

    if statut:
        interventions = interventions.filter(
            statut_twimm__iexact=statut
        )

    statuts_disponibles = (
        Intervention.objects
        .exclude(statut_twimm='')
        .values_list('statut_twimm', flat=True)
        .distinct()
        .order_by('statut_twimm')
    )

    context = {
        'interventions': interventions,
        'recherche': recherche,
        'classification_selectionnee': classification,
        'statut_selectionne': statut,
        'statuts_disponibles': statuts_disponibles,
        'total': interventions.count(),
    }

    return render(request, 'dashboard/interventions.html', context)


@login_required
def modifier_statut(request, pk):
    if request.method != 'POST':
        return redirect('liste_interventions')

    intervention = get_object_or_404(Intervention, pk=pk)

    ancien_statut = intervention.statut_interne
    nouveau_statut = request.POST.get('statut_interne', '')

    statuts_autorises = dict(Intervention.STATUTS_INTERNES)

    if nouveau_statut not in statuts_autorises:
        messages.error(
            request,
            "Le statut sélectionné n'est pas valide."
        )
        return redirect('liste_interventions')

    if ancien_statut != nouveau_statut:

        # Recherche du passage principal : numéro 1
        passage_principal = (
            intervention.passages_planifies
            .filter(numero_passage=1)
            .select_related('technicien__planificatrice')
            .first()
        )

        # Identification de la planificatrice propriétaire
        if passage_principal and passage_principal.technicien:
            planificatrice_concernee = (
                passage_principal.technicien.planificatrice
            )
        else:
            planificatrice_concernee = None

        # Mise à jour du statut du BI
        intervention.statut_interne = nouveau_statut
        intervention.save(update_fields=['statut_interne'])

        # Enregistrement de la modification dans l'historique
        HistoriqueModification.objects.create(
            intervention=intervention,
            passage=passage_principal,
            numero_bi=str(intervention.numero_twimm),
            planificatrice_concernee=planificatrice_concernee,
            auteur=request.user,
            type_modification="Modification du statut",
            anciennes_valeurs={
                "statut": ancien_statut
            },
            nouvelles_valeurs={
                "statut": nouveau_statut
            },
            details=(
                f"Statut modifié pour le BI "
                f"{intervention.numero_twimm}."
            )
        )

    messages.success(
        request,
        f"Le statut du BI {intervention.numero_twimm} "
        f"a été modifié : {statuts_autorises[nouveau_statut]}."
    )

    return redirect('liste_interventions')


@login_required
def planning_hebdomadaire(request):
    valeur_semaine = request.GET.get('semaine')
    planificatrice_selectionnee = request.GET.get('planificatrice', '')
    technicien_selectionne = request.GET.get('technicien', '')

    try:
        date_reference = (
            date.fromisoformat(valeur_semaine)
            if valeur_semaine
            else timezone.localdate()
        )
    except ValueError:
        date_reference = timezone.localdate()

    lundi = date_reference - timedelta(days=date_reference.weekday())
    vendredi = lundi + timedelta(days=4)

    jours = [
        {
            'date': lundi + timedelta(days=i),
            'nom': ['Lundi', 'Mardi', 'Mercredi', 'Jeudi', 'Vendredi'][i],
        }
        for i in range(5)
    ]

    heure_debut_journee = time(8, 30)
    heure_fin_journee = time(17, 30)

    planificatrices = User.objects.filter(
        username__in=[
            'lorraine', 'chloe', 'karoline', 'loulia', 'adelina'
        ],
        is_active=True
    ).order_by('first_name')

    # Sélection automatique de la planificatrice connectée
    # uniquement si aucun filtre n'a été explicitement choisi.
    if (
        'planificatrice' not in request.GET
        and planificatrices.filter(username=request.user.username).exists()
    ):
        planificatrice_selectionnee = request.user.username

    techniciens = Technicien.objects.filter(
        actif=True
    ).select_related('planificatrice').order_by('nom')

    if planificatrice_selectionnee:
        if planificatrices.filter(
            username=planificatrice_selectionnee
        ).exists():
            techniciens = techniciens.filter(
                planificatrice__username=planificatrice_selectionnee
            )
        else:
            planificatrice_selectionnee = ''

    techniciens_disponibles = techniciens

    if technicien_selectionne:
        if techniciens.filter(pk=technicien_selectionne).exists():
            techniciens = techniciens.filter(
                pk=technicien_selectionne
            )
        else:
            technicien_selectionne = ''

    planning = []

    for technicien in techniciens:
        passages = list(
            PassagePlanifie.objects.filter(
                technicien=technicien,
                date_prevue__range=(lundi, vendredi)
            ).exclude(
                # Les passages reportés/annulés restent en base et dans
                # l'historique, mais ne doivent plus encombrer le planning actif.
                statut__in=["ANNULE", "REPORTE"]
            ).select_related(
                'intervention'
            ).order_by(
                'date_prevue',
                'ordre_jour',
                'heure_debut'
            )
        )

        for passage in passages:
            debut = datetime.combine(
                passage.date_prevue,
                passage.heure_debut
            )
            fin = datetime.combine(
                passage.date_prevue,
                passage.heure_fin
            )
            debut_journee = datetime.combine(
                passage.date_prevue,
                heure_debut_journee
            )
            fin_journee = datetime.combine(
                passage.date_prevue,
                heure_fin_journee
            )

            duree = max(
                0,
                int((fin - debut).total_seconds() / 60)
            )

            minutes_avant = int(
                (debut - debut_journee).total_seconds() / 60
            )

            minutes_apres = int(
                (fin_journee - debut).total_seconds() / 60
            )

            passage.position_top = max(0, minutes_avant)
            passage.hauteur_bloc = max(
                25,
                min(duree, max(0, minutes_apres))
            )

            passage.hors_horaires = (
                passage.heure_debut < heure_debut_journee
                or passage.heure_fin > heure_fin_journee
            )

        jours_technicien = []

        for jour in jours:
            jours_technicien.append({
                'date': jour['date'],
                'nom': jour['nom'],
                'passages': [
                    passage for passage in passages
                    if passage.date_prevue == jour['date']
                ],
            })

        planning.append({
            'technicien': technicien,
            'jours': jours_technicien,
        })

    context = {
        'planning': planning,
        'jours': jours,
        'lundi': lundi,
        'vendredi': vendredi,
        'semaine_precedente': lundi - timedelta(days=7),
        'semaine_suivante': lundi + timedelta(days=7),
        'planificatrices': planificatrices,
        'techniciens_disponibles': techniciens_disponibles,
        'planificatrice_selectionnee': planificatrice_selectionnee,
        'technicien_selectionne': technicien_selectionne,
    }

    return render(
        request,
        'dashboard/planning.html',
        context
    )


@login_required
def historique_modifications(request):

    if request.user.is_superuser:
        historiques = HistoriqueModification.objects.all()
    else:
        historiques = HistoriqueModification.objects.filter(
            Q(planificatrice_concernee=request.user)
            | Q(auteur=request.user)
        )

    historiques = historiques.select_related(
        'passage',
        'intervention',
        'planificatrice_concernee',
        'auteur'
    ).order_by('-date_modification')

    return render(
        request,
        'dashboard/historique.html',
        {
            'historiques': historiques
        }
    )
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from django.shortcuts import render, redirect

from twimm_import.planning_forms import AffectationBIForm
from twimm_import.planning_services import (
    calculer_duree,
    verifier_affectation,
)
from twimm_import.models import PassagePlanifie, HistoriqueModification


@login_required
def affecter_bi(request):
    if request.method == "POST":
        form = AffectationBIForm(request.POST)

        if form.is_valid():
            planificatrice = form.cleaned_data["planificatrice"]
            technicien = form.cleaned_data["technicien"]
            intervention = form.cleaned_data["intervention"]
            date_prevue = form.cleaned_data["date_prevue"]
            heure_debut = form.cleaned_data["heure_debut"]
            numero_passage = form.cleaned_data["numero_passage"]
            commentaire = form.cleaned_data["commentaire"]

            if technicien.planificatrice_id != planificatrice.id:
                form.add_error(
                    "technicien",
                    "Ce technicien ne dépend pas de cette planificatrice."
                )
            elif not request.user.is_superuser and (
                request.user.id != planificatrice.id
            ):
                form.add_error(
                    None,
                    "Vous ne pouvez pas affecter les BI d'une autre équipe."
                )
            else:
                try:
                    duree = calculer_duree(intervention)

                    heure_fin = verifier_affectation(
                        technicien,
                        intervention,
                        date_prevue,
                        heure_debut,
                        duree,
                    )

                    with transaction.atomic():
                        passages_existants = PassagePlanifie.objects.filter(
                            technicien=technicien,
                            date_prevue=date_prevue,
                        ).exclude(
                            statut__in=["ANNULE", "REPORTE"]
                        ).count()

                        passage = PassagePlanifie.objects.create(
                            intervention=intervention,
                            technicien=technicien,
                            date_prevue=date_prevue,
                            heure_debut=heure_debut,
                            heure_fin=heure_fin,
                            numero_passage=numero_passage,
                            ordre_jour=passages_existants + 1,
                            statut="PROPOSE",
                            commentaire=commentaire,
                        )

                        HistoriqueModification.objects.create(
                            passage=passage,
                            intervention=intervention,
                            numero_bi=intervention.numero_twimm,
                            planificatrice_concernee=planificatrice,
                            auteur=request.user,
                            type_modification="AFFECTATION_PROPOSEE",
                            nouvelles_valeurs={
                                "technicien": technicien.nom,
                                "date": str(date_prevue),
                                "heure_debut": str(heure_debut),
                                "heure_fin": str(heure_fin),
                                "statut": "PROPOSE",
                            },
                            details="Proposition d'affectation créée.",
                        )

                    messages.success(
                        request,
                        f"BI {intervention.numero_twimm} proposée "
                        f"à {technicien.nom}, de {heure_debut} à {heure_fin}."
                    )
                    return redirect("planning")

                except ValueError as erreur:
                    form.add_error(None, str(erreur))

    else:
        form = AffectationBIForm()

    return render(
        request,
        "dashboard/affecter_bi.html",
        {"form": form},
    )
from django.views.decorators.http import require_POST

@login_required
@require_POST
def gerer_proposition(request, pk):
    action = request.POST.get("action", "").strip().upper()

    transitions = {
        "VALIDER": ("VALIDE", "Validation d'une proposition"),
        "ANNULER": ("ANNULE", "Annulation d'une proposition"),
    }

    if action not in transitions:
        messages.error(request, "Action non autorisée.")
        return redirect("planning")

    nouveau_statut, libelle = transitions[action]

    with transaction.atomic():
        passage = get_object_or_404(
            PassagePlanifie.objects.select_for_update().select_related(
                "technicien__planificatrice",
                "intervention",
            ),
            pk=pk,
        )

        if not request.user.is_superuser:
            if (
                passage.technicien is None
                or passage.technicien.planificatrice_id != request.user.id
            ):
                messages.error(
                    request,
                    "Vous ne pouvez pas gérer le planning d'une autre équipe.",
                )
                return redirect("planning")

        if passage.statut != "PROPOSE":
            messages.error(
                request,
                "Seules les propositions en attente peuvent être validées ou annulées.",
            )
            return redirect("planning")

        ancien_statut = passage.statut
        passage.statut = nouveau_statut
        passage.save(update_fields=["statut", "derniere_mise_a_jour"])

        planificatrice = (
            passage.technicien.planificatrice
            if passage.technicien else None
        )

        HistoriqueModification.objects.create(
            passage=passage,
            intervention=passage.intervention,
            numero_bi=str(passage.intervention.numero_twimm),
            planificatrice_concernee=planificatrice,
            auteur=request.user,
            type_modification=libelle,
            anciennes_valeurs={"statut": ancien_statut},
            nouvelles_valeurs={"statut": nouveau_statut},
            details=(
                f"{libelle} pour le BI "
                f"{passage.intervention.numero_twimm}."
            ),
        )

    messages.success(
        request,
        f"BI {passage.intervention.numero_twimm} : {libelle.lower()}."
    )
    return redirect("planning")
from django.db import transaction
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_http_methods

from twimm_import.report_forms import ReporterPassageForm
from twimm_import.planning_services import (
    calculer_duree, verifier_affectation, obtenir_jours_autorises, est_ferie_france,
)
from twimm_import.automatic_planning import _secteur_compatible


def _proposer_alternatives_indisponibilite(passage, techniciens, horizon=20, limite=5):
    """
    Recherche des insertions au début, entre deux BI et en fin de tournée.
    Les trajets routiers fiables servent à vérifier les marges de déplacement
    et à classer les suggestions. Les estimations de secours ne sont jamais
    utilisées comme preuve qu'un déplacement est faisable.
    """
    from datetime import time as time_type
    from math import ceil

    from django.utils import timezone
    from twimm_import.routing_service import geocoder_adresse, calculer_trajet

    try:
        duree = calculer_duree(passage.intervention)
    except ValueError:
        return []

    intervention_cible = passage.intervention

    def adresse_intervention(intervention):
        adresse = (
            getattr(intervention, "adresse_corrigee", "")
            or getattr(intervention, "adresse", "")
            or ""
        ).strip()
        code_postal = (getattr(intervention, "code_postal", "") or "").strip()
        ville = (getattr(intervention, "ville", "") or "").strip()
        return ", ".join(part for part in (adresse, code_postal, ville) if part) or None

    coordonnees_cache = {}

    def coordonnees(intervention):
        identifiant = intervention.pk
        if identifiant in coordonnees_cache:
            return coordonnees_cache[identifiant]

        adresse = adresse_intervention(intervention)
        if not adresse:
            coordonnees_cache[identifiant] = None
            return None

        try:
            resultat = geocoder_adresse(adresse)
            coords = (
                (float(resultat["latitude"]), float(resultat["longitude"]))
                if resultat else None
            )
        except (KeyError, TypeError, ValueError):
            coords = None

        coordonnees_cache[identifiant] = coords
        return coords

    def trajet_entre(intervention_depart, intervention_arrivee):
        coords_depart = coordonnees(intervention_depart)
        coords_arrivee = coordonnees(intervention_arrivee)
        if not coords_depart or not coords_arrivee:
            return None

        try:
            resultat = calculer_trajet(coords_depart, coords_arrivee)
            if resultat and resultat.get("fiable") is True:
                return resultat
        except (TypeError, ValueError):
            pass
        return None

    def arrondir_quart_heure(minutes):
        return int(ceil(float(minutes) / 15.0) * 15)

    def ajouter_minutes(heure, minutes):
        return (datetime.combine(date.today(), heure) + timedelta(minutes=minutes)).time()

    debut_recherche = max(passage.date_prevue, timezone.localdate()) + timedelta(days=1)
    suggestions = []
    jour = debut_recherche
    jours_ouvres_examines = 0
    techniciens = list(techniciens)

    while jours_ouvres_examines < horizon:
        if jour.weekday() > 4 or est_ferie_france(jour):
            jour += timedelta(days=1)
            continue
        jours_ouvres_examines += 1

        for technicien in techniciens:
            if not _secteur_compatible(technicien, intervention_cible):
                continue
            if jour.weekday() not in obtenir_jours_autorises(technicien):
                continue

            passages_jour = list(
                PassagePlanifie.objects.filter(
                    technicien=technicien,
                    date_prevue=jour,
                )
                .exclude(statut__in=["ANNULE", "REPORTE"])
                .exclude(pk=passage.pk)
                .select_related("intervention")
                .order_by("heure_debut", "heure_fin")
            )

            # Intervalles : avant la première BI, entre deux BI, après la dernière.
            if not passages_jour:
                intervalles = [(None, None)]
            else:
                intervalles = [(None, passages_jour[0])]
                intervalles.extend(zip(passages_jour, passages_jour[1:]))
                intervalles.append((passages_jour[-1], None))

            for precedente, suivante in intervalles:
                trajet_entrant = None
                trajet_sortant = None

                if precedente is None:
                    heure_min = time_type(8, 30)
                else:
                    trajet_entrant = trajet_entre(precedente.intervention, intervention_cible)
                    marge_entrante = (
                        arrondir_quart_heure(trajet_entrant["duree_minutes"])
                        if trajet_entrant else 15
                    )
                    heure_min = ajouter_minutes(precedente.heure_fin, marge_entrante)

                if heure_min < time_type(8, 30):
                    heure_min = time_type(8, 30)

                debut_dt = datetime.combine(jour, heure_min)
                fin_dt = debut_dt + duree

                # Aucune BI ne peut chevaucher la pause de 12h à 13h.
                if debut_dt.time() < time_type(12, 0) and fin_dt.time() > time_type(12, 0):
                    heure_min = time_type(13, 0)
                    debut_dt = datetime.combine(jour, heure_min)
                    fin_dt = debut_dt + duree
                elif time_type(12, 0) <= debut_dt.time() < time_type(13, 0):
                    heure_min = time_type(13, 0)
                    debut_dt = datetime.combine(jour, heure_min)
                    fin_dt = debut_dt + duree

                if suivante is not None:
                    trajet_sortant = trajet_entre(intervention_cible, suivante.intervention)
                    marge_sortante = (
                        arrondir_quart_heure(trajet_sortant["duree_minutes"])
                        if trajet_sortant else 15
                    )
                    limite_fin = (
                        datetime.combine(jour, suivante.heure_debut)
                        - timedelta(minutes=marge_sortante)
                    )
                    if fin_dt > limite_fin:
                        continue

                try:
                    heure_fin = verifier_affectation(
                        technicien,
                        intervention_cible,
                        jour,
                        heure_min,
                        duree,
                        passage_a_exclure=passage,
                    )
                except ValueError:
                    continue

                trajets_connus = [
                    trajet for trajet in (trajet_entrant, trajet_sortant)
                    if trajet is not None
                ]
                # Un trajet est verifie uniquement si au moins un trajet
                # reel entre deux BI a ete calcule.
                trajet_verifie = bool(trajets_connus) and (
                    (precedente is None or trajet_entrant is not None)
                    and (suivante is None or trajet_sortant is not None)
                )

                suggestions.append({
                    "technicien": technicien,
                    "date": jour,
                    "heure_debut": heure_min,
                    "heure_fin": heure_fin,
                    "nb_passages": len(passages_jour),
                    "meme_technicien": technicien.pk == passage.technicien_id,
                    "position_tournee": (
                        "debut" if precedente is None
                        else "fin" if suivante is None
                        else "milieu"
                    ),
                    "trajet_verifie": trajet_verifie,
                    "temps_deplacement_minutes": round(
                        sum(t["duree_minutes"] for t in trajets_connus), 1
                    ),
                    "distance_deplacement_km": round(
                        sum(t["distance_km"] for t in trajets_connus), 2
                    ),
                    "classement_detail": (
                        "Temps routiers vérifiés par OpenRouteService"
                        if trajet_verifie
                        else "Temps routier incomplet : adresse ou service indisponible"
                    ),
                })

        if len(suggestions) >= limite * 4:
            break
        jour += timedelta(days=1)

    suggestions.sort(key=lambda item: (
        not item["trajet_verifie"],
        item["temps_deplacement_minutes"] if item["trajet_verifie"] else float("inf"),
        item["distance_deplacement_km"] if item["trajet_verifie"] else float("inf"),
        not item["meme_technicien"],
        item["nb_passages"],
        item["date"],
        item["heure_debut"],
        item["technicien"].nom,
    ))
    return suggestions[:limite]

@login_required
@require_http_methods(["GET", "POST"])
def reporter_passage(request, pk):

    passage = get_object_or_404(
        PassagePlanifie.objects.select_related(
            "intervention",
            "technicien__planificatrice",
        ),
        pk=pk,
    )

    if not request.user.is_superuser:
        if (
            passage.technicien is None
            or passage.technicien.planificatrice_id != request.user.id
        ):
            messages.error(
                request,
                "Vous ne pouvez pas reporter une BI d'une autre équipe.",
            )
            return redirect("planning")

    if passage.statut not in ["PROPOSE", "VALIDE"]:
        messages.error(
            request,
            "Seuls les passages proposés ou validés peuvent être reportés.",
        )
        return redirect("planning")

    if request.method == "POST":
        form = ReporterPassageForm(request.POST)

        if form.is_valid():
            technicien = form.cleaned_data["technicien"]
            date_prevue = form.cleaned_data["date_prevue"]
            heure_debut = form.cleaned_data["heure_debut"]
            commentaire = form.cleaned_data["commentaire"]

            if not request.user.is_superuser and (
                technicien.planificatrice_id != request.user.id
            ):
                form.add_error(
                    "technicien",
                    "Vous ne pouvez choisir qu'un technicien de votre équipe.",
                )
            else:
                try:
                    duree = calculer_duree(passage.intervention)

                    with transaction.atomic():
                        passage = get_object_or_404(
                            PassagePlanifie.objects.select_for_update().select_related(
                                "intervention",
                                "technicien__planificatrice",
                            ),
                            pk=pk,
                        )

                        if passage.statut not in ["PROPOSE", "VALIDE"]:
                            raise ValueError(
                                "Ce passage a déjà été modifié. Actualisez le planning."
                            )

                        heure_fin = verifier_affectation(
                            technicien,
                            passage.intervention,
                            date_prevue,
                            heure_debut,
                            duree,
                            passage_a_exclure=passage,
                        )

                        ancien_statut = passage.statut
                        ancien_technicien = passage.technicien
                        anciennes_valeurs = {
                            "statut": ancien_statut,
                            "technicien": (
                                ancien_technicien.nom
                                if ancien_technicien else None
                            ),
                            "date": str(passage.date_prevue),
                            "heure_debut": str(passage.heure_debut),
                            "heure_fin": str(passage.heure_fin),
                        }

                        passages_existants = PassagePlanifie.objects.filter(
                            technicien=technicien,
                            date_prevue=date_prevue,
                        ).exclude(
                            statut__in=["ANNULE", "REPORTE"]
                        ).count()

                        passage.statut = "REPORTE"
                        passage.commentaire = (
                            f"{passage.commentaire}\n"
                            f"Report : {commentaire}"
                        ).strip()
                        passage.save(
                            update_fields=[
                                "statut",
                                "commentaire",
                                "derniere_mise_a_jour",
                            ]
                        )

                        nouveau_passage = PassagePlanifie.objects.create(
                            intervention=passage.intervention,
                            technicien=technicien,
                            date_prevue=date_prevue,
                            heure_debut=heure_debut,
                            heure_fin=heure_fin,
                            numero_passage=passage.numero_passage,
                            ordre_jour=passages_existants + 1,
                            statut="PROPOSE",
                            commentaire=commentaire,
                        )

                        planificatrice = technicien.planificatrice

                        HistoriqueModification.objects.create(
                            passage=passage,
                            intervention=passage.intervention,
                            numero_bi=str(passage.intervention.numero_twimm),
                            planificatrice_concernee=planificatrice,
                            auteur=request.user,
                            type_modification="REPORT_PASSAGE_INITIAL",
                            anciennes_valeurs=anciennes_valeurs,
                            nouvelles_valeurs={"statut": "REPORTE"},
                            details="Ancien passage conservé comme reporté.",
                        )

                        HistoriqueModification.objects.create(
                            passage=nouveau_passage,
                            intervention=passage.intervention,
                            numero_bi=str(passage.intervention.numero_twimm),
                            planificatrice_concernee=planificatrice,
                            auteur=request.user,
                            type_modification="NOUVEAU_PASSAGE_APRES_REPORT",
                            anciennes_valeurs={},
                            nouvelles_valeurs={
                                "statut": "PROPOSE",
                                "technicien": technicien.nom,
                                "date": str(date_prevue),
                                "heure_debut": str(heure_debut),
                                "heure_fin": str(heure_fin),
                            },
                            details="Nouveau passage créé après report.",
                        )

                    messages.success(
                        request,
                        f"BI {passage.intervention.numero_twimm} reportée. "
                        f"Nouveau passage proposé à {technicien.nom}.",
                    )
                    return redirect("planning")

                except ValueError as erreur:
                    form.add_error(None, str(erreur))

    else:
        initial = {"technicien": passage.technicien_id}
        if request.GET.get("technicien"):
            initial["technicien"] = request.GET.get("technicien")
        if request.GET.get("date_prevue"):
            initial["date_prevue"] = request.GET.get("date_prevue")
        if request.GET.get("heure_debut"):
            initial["heure_debut"] = request.GET.get("heure_debut")
        form = ReporterPassageForm(initial=initial)

    if request.user.is_superuser:
        techniciens_suggestions = Technicien.objects.filter(actif=True).select_related("planificatrice")
    else:
        techniciens_suggestions = Technicien.objects.filter(
            actif=True, planificatrice=request.user
        ).select_related("planificatrice")
    suggestions = _proposer_alternatives_indisponibilite(
        passage, techniciens_suggestions
    )

    return render(
        request,
        "dashboard/reporter_passage.html",
        {
            "form": form,
            "passage": passage,
            "suggestions": suggestions,
        },
    )


@login_required
@require_POST
def modifier_passage_planning(request, pk):
    """
    Déplace un passage en conservant l'ancien en historique.
    Toute modification crée une nouvelle proposition à valider.
    """
    passage = get_object_or_404(
        PassagePlanifie.objects.select_related(
            "intervention", "technicien__planificatrice"
        ),
        pk=pk,
    )

    if passage.statut not in ["PROPOSE", "VALIDE"]:
        message = "Seuls les passages proposés ou validés peuvent être déplacés."
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return JsonResponse({"ok": False, "error": message}, status=400)
        messages.error(request, message)
        return redirect("planning")

    if not request.user.is_superuser and (
        passage.technicien is None
        or passage.technicien.planificatrice_id != request.user.id
    ):
        message = "Vous ne pouvez pas modifier le planning d'une autre équipe."
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return JsonResponse({"ok": False, "error": message}, status=403)
        messages.error(request, message)
        return redirect("planning")

    date_prevue = parse_date(request.POST.get("date_prevue", ""))
    heure_debut = parse_time(request.POST.get("heure_debut", ""))
    technicien_id = request.POST.get("technicien", "")
    commentaire = request.POST.get("commentaire", "").strip()

    if not date_prevue or not heure_debut:
        message = "Veuillez renseigner une date et une heure valides."
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return JsonResponse({"ok": False, "error": message}, status=400)
        messages.error(request, message)
        return redirect("planning")

    technicien = get_object_or_404(Technicien, pk=technicien_id, actif=True)
    if not request.user.is_superuser and technicien.planificatrice_id != request.user.id:
        message = "Vous ne pouvez choisir qu'un technicien de votre équipe."
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return JsonResponse({"ok": False, "error": message}, status=403)
        messages.error(request, message)
        return redirect("planning")

    try:
        duree = calculer_duree(passage.intervention)
        with transaction.atomic():
            passage = PassagePlanifie.objects.select_for_update().select_related(
                "intervention", "technicien__planificatrice"
            ).get(pk=pk)

            if passage.statut not in ["PROPOSE", "VALIDE"]:
                raise ValueError("Ce passage a déjà été modifié. Actualisez le planning.")

            heure_fin = verifier_affectation(
                technicien=technicien,
                intervention=passage.intervention,
                date_prevue=date_prevue,
                heure_debut=heure_debut,
                duree=duree,
                passage_a_exclure=passage,
            )

            ancien_technicien = passage.technicien
            anciennes_valeurs = {
                "statut": passage.statut,
                "technicien": ancien_technicien.nom if ancien_technicien else None,
                "date": str(passage.date_prevue),
                "heure_debut": str(passage.heure_debut),
                "heure_fin": str(passage.heure_fin),
            }

            ordre = PassagePlanifie.objects.filter(
                technicien=technicien,
                date_prevue=date_prevue,
            ).exclude(statut__in=["ANNULE", "REPORTE"]).count() + 1

            passage.statut = "REPORTE"
            passage.commentaire = (
                f"{passage.commentaire}\nDéplacement proposé : {commentaire}"
            ).strip()
            passage.save(update_fields=["statut", "commentaire", "derniere_mise_a_jour"])

            nouveau_passage = PassagePlanifie.objects.create(
                intervention=passage.intervention,
                technicien=technicien,
                date_prevue=date_prevue,
                heure_debut=heure_debut,
                heure_fin=heure_fin,
                numero_passage=passage.numero_passage,
                ordre_jour=ordre,
                statut="PROPOSE",
                commentaire=commentaire or "Déplacement proposé depuis le planning.",
            )

            planificatrice = technicien.planificatrice
            HistoriqueModification.objects.create(
                passage=passage,
                intervention=passage.intervention,
                numero_bi=str(passage.intervention.numero_twimm),
                planificatrice_concernee=planificatrice,
                auteur=request.user,
                type_modification="ANCIEN_PASSAGE_APRES_DEPLACEMENT",
                anciennes_valeurs=anciennes_valeurs,
                nouvelles_valeurs={"statut": "REPORTE"},
                details="Ancien passage conservé après une demande de déplacement.",
            )
            HistoriqueModification.objects.create(
                passage=nouveau_passage,
                intervention=passage.intervention,
                numero_bi=str(passage.intervention.numero_twimm),
                planificatrice_concernee=planificatrice,
                auteur=request.user,
                type_modification="DEPLACEMENT_PROPOSE",
                anciennes_valeurs=anciennes_valeurs,
                nouvelles_valeurs={
                    "statut": "PROPOSE",
                    "technicien": technicien.nom,
                    "date": str(date_prevue),
                    "heure_debut": str(heure_debut),
                    "heure_fin": str(heure_fin),
                },
                details="Nouvelle proposition créée par déplacement depuis le planning.",
            )

        message = (
            f"Déplacement du BI {passage.intervention.numero_twimm} proposé. "
            "La nouvelle position reste à valider."
        )
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return JsonResponse({"ok": True, "message": message})
        messages.success(request, message)
    except ValueError as erreur:
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return JsonResponse({"ok": False, "error": str(erreur)}, status=400)
        messages.error(request, str(erreur))

    return redirect("planning")

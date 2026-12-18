"""Moteur de préplanification SMART PLANNING BHP.

Le moteur crée uniquement des propositions internes : il ne confirme jamais
un rendez-vous dans TWIMM. Il utilise les secteurs déclarés, les créneaux
libres et une proximité géographique indicative (commune / code postal).
Les distances et temps de trajet routiers ne sont pas calculés ici.
"""
from datetime import datetime, time, timedelta
import re
import unicodedata

from django.db import transaction

from .models import HistoriqueModification, PassagePlanifie
from .planning_services import calculer_duree, obtenir_jours_autorises, verifier_affectation, est_ferie_france

START = time(8, 30)
END = time(17, 30)
LUNCH_START = time(12, 0)
LUNCH_END = time(13, 0)

# Communes explicitement identifiées dans les règles de sectorisation BHP.
# Les communes de Seine-et-Marne non classées restent à vérifier manuellement.
SEINE_ET_MARNE_NORD = {
    'MEAUX', 'TORCY', 'LAGNY SUR MARNE', 'CHELLES',
    'BUSSY SAINT GEORGES', 'VILLEPARISIS', 'COULOMMIERS',
    'LA FERTE GAUCHER', 'PONTAULT COMBAULT',
}
SEINE_ET_MARNE_SUD = {
    'MELUN', 'FONTAINEBLEAU', 'PROVINS',
}


def _normaliser(value):
    value = unicodedata.normalize('NFKD', str(value or ''))
    value = ''.join(char for char in value if not unicodedata.combining(char))
    value = value.upper().replace('-', ' ').replace("'", ' ')
    return re.sub(r'\s+', ' ', value).strip()


def _date_sort_key(intervention):
    raw = (intervention.date_creation or '').strip()
    for fmt in ('%d/%m/%Y %H:%M:%S', '%d/%m/%Y', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d'):
        try:
            return datetime.strptime(raw, fmt)
        except ValueError:
            pass
    return datetime.max


def _departement_du_bi(intervention):
    cp = ''.join(c for c in (intervention.code_postal or '') if c.isdigit())
    if len(cp) < 2:
        return ''
    if cp.startswith(('97', '98')) and len(cp) >= 3:
        return cp[:3]
    return cp[:2]


def _zone_77(intervention):
    """Retourne NORD, SUD ou INCONNU selon les communes validées par BHP."""
    commune = _normaliser(intervention.ville)
    if commune in SEINE_ET_MARNE_NORD:
        return 'NORD'
    if commune in SEINE_ET_MARNE_SUD:
        return 'SUD'
    return 'INCONNU'


def _secteur_compatible(technicien, intervention):
    """Vérifie une correspondance explicite entre secteur du technicien et BI.

    Accepte les départements numériques (ex. 93, 92, 95) et les zones
    "77 nord" / "77 sud". Pour le 77, une commune non classée n'est jamais
    attribuée automatiquement : elle reste à vérifier par la planificatrice.
    """
    department = _departement_du_bi(intervention)
    commune = _normaliser(intervention.ville)
    # Si une commune est présente dans le référentiel, son secteur validé
    # devient la référence prioritaire pour éviter une attribution approximative.
    try:
        from dashboard.models import CommuneReference
        commune_query = CommuneReference.objects.select_related(
            "department", "sector"
        ).filter(name__iexact=(intervention.ville or "").strip())
        if intervention.code_postal:
            commune_query = commune_query.filter(postal_code=intervention.code_postal)
        reference = commune_query.first()
    except Exception:
        reference = None

    raw_departments = (technicien.departements or '').replace(';', ',')
    entries = [_normaliser(part) for part in raw_departments.split(',') if part.strip()]
    numeric_departments = {entry for entry in entries if entry.isdigit()}
    zone_77 = {entry.replace('77 ', '').strip() for entry in entries if entry in {'77 NORD', '77 SUD'}}

    sector_text = _normaliser(technicien.secteurs)
    commune_in_sector = bool(commune and sector_text and commune in sector_text)

    if reference and reference.sector:
        sector_name = _normaliser(reference.sector.name)
        if sector_name and (
            sector_name in sector_text
            or sector_name in entries
            or f"{reference.department.code} {sector_name}" in entries
        ):
            return True
        if reference.department.code in numeric_departments and not sector_name:
            return True
        return False

    if department == '77':
        zone = _zone_77(intervention)
        if zone == 'INCONNU':
            return commune_in_sector
        return zone in zone_77 or commune_in_sector

    if department and department in numeric_departments:
        return True
    if commune_in_sector:
        return True
    return False


def _proximite_locale(technicien, intervention, day):
    """Score indicatif : même commune, même secteur postal, puis autre zone.

    Ce score ne représente ni des kilomètres ni un temps de trajet routier.
    """
    target_city = _normaliser(intervention.ville)
    target_postal = ''.join(c for c in (intervention.code_postal or '') if c.isdigit())
    same_city = 0
    same_postal_area = 0
    passages = PassagePlanifie.objects.filter(
        technicien=technicien,
        date_prevue=day,
    ).exclude(statut__in=['ANNULE', 'REPORTE']).select_related('intervention')
    for passage in passages:
        other = passage.intervention
        if target_city and _normaliser(other.ville) == target_city:
            same_city += 1
        other_postal = ''.join(c for c in (other.code_postal or '') if c.isdigit())
        if target_postal and other_postal and target_postal[:3] == other_postal[:3]:
            same_postal_area += 1
    # Plus la valeur est basse, plus la proximité indicative est forte.
    return (0 if same_city else 1 if same_postal_area else 2, -same_city, -same_postal_area)


def _duree_pour_preplanification(intervention):
    """Retourne la durée de planification sans modifier les données Twimm.

    Pour le type validé par BHP, une durée Twimm nulle/invalide est remplacée
    par une proposition de 30 minutes. La planificatrice peut la corriger.
    """
    try:
        return calculer_duree(intervention), False
    except ValueError:
        type_bi = _normaliser(intervention.type_intervention)
        regle_type = 'CAFARDS PAR INSECTICIDE + GEL GOLIATH PP'
        if type_bi == _normaliser(regle_type):
            return timedelta(minutes=30), True
        raise


def generer_propositions(interventions, techniciens, date_debut, horizon_jours=20):
    """Crée des passages proposés, sans toucher aux BI déjà planifiés/verrouillés."""
    from dashboard.models import PlanningSettings, InterventionTypeRule
    config = PlanningSettings.current()
    horizon_jours = config.max_horizon_days
    start_time = config.workday_start
    end_time = config.workday_end
    lunch_start = config.lunch_start
    lunch_end = config.lunch_end

    created, skipped = [], []
    technicians = [t for t in techniciens if t.actif]
    if not technicians:
        return created, [(None, 'Aucun technicien actif dans cette équipe.')]

    active_bi_ids = set(PassagePlanifie.objects.exclude(
        statut__in=['ANNULE', 'REPORTE']
    ).values_list('intervention_id', flat=True))
    daily_counts, day_load = {}, {}
    for passage in PassagePlanifie.objects.filter(
        technicien__in=technicians,
        date_prevue__gte=date_debut,
        date_prevue__lte=date_debut + timedelta(days=horizon_jours),
    ).exclude(statut__in=['ANNULE', 'REPORTE']):
        key = (passage.technicien_id, passage.date_prevue)
        daily_counts[key] = daily_counts.get(key, 0) + 1
        minutes = int((datetime.combine(passage.date_prevue, passage.heure_fin) - datetime.combine(passage.date_prevue, passage.heure_debut)).total_seconds() // 60)
        day_load[key] = day_load.get(key, 0) + max(0, minutes)

    rule_priorities = {
        _normaliser(rule.name): rule.priority
        for rule in InterventionTypeRule.objects.filter(active=True)
    }
    def intervention_priority(bi):
        return rule_priorities.get(_normaliser(bi.type_intervention), 3)

    if config.prioritize_oldest:
        ordered_interventions = sorted(
            interventions,
            key=lambda bi: (_date_sort_key(bi), intervention_priority(bi))
        )
    else:
        ordered_interventions = sorted(
            interventions,
            key=lambda bi: (intervention_priority(bi), _date_sort_key(bi))
        )
    for bi in ordered_interventions:
        if bi.pk in active_bi_ids:
            skipped.append((bi, 'Une affectation active existe déjà.'))
            continue
        if not (bi.adresse_corrigee or bi.adresse) or not (bi.ville or bi.code_postal):
            skipped.append((bi, 'Adresse incomplète : correction nécessaire.'))
            continue
        rule = InterventionTypeRule.objects.filter(
            name__iexact=bi.type_intervention, active=True
        ).first()
        try:
            duration, duree_proposee_par_regle = _duree_pour_preplanification(bi)
        except ValueError as exc:
            if rule:
                duration = timedelta(minutes=rule.default_duration_minutes)
                duree_proposee_par_regle = True
            else:
                skipped.append((bi, str(exc)))
                continue

        candidates = [t for t in technicians if _secteur_compatible(t, bi)]
        secteur_a_verifier = False
        motif_verification_secteur = ''
        if not candidates:
            # Aucun secteur déclaré ne correspond : on répartit tout de même la BI
            # entre les techniciens de l'équipe, avec une alerte explicite.
            # Cela ne vaut jamais validation géographique.
            candidates = list(technicians)
            secteur_a_verifier = True
            if _departement_du_bi(bi) == '77' and _zone_77(bi) == 'INCONNU':
                motif_verification_secteur = (
                    'COMMUNE DU 77 NON CLASSÉE NORD/SUD : vérifier et confirmer '
                    'le secteur avant validation.'
                )
            else:
                motif_verification_secteur = (
                    'SECTEUR NON CONFIRMÉ : vérifier que l’adresse appartient '
                    'bien au secteur du technicien avant validation.'
                )

        placed = False
        for day_offset in range(horizon_jours + 1):
            day = date_debut + timedelta(days=day_offset)
            if day.weekday() > (5 if config.include_saturday else 4) or est_ferie_france(day):
                continue
            def candidate_score(tech):
                proximity = _proximite_locale(tech, bi, day) if config.optimize_local_proximity else (0, 0, 0)
                return (
                    proximity,
                    daily_counts.get((tech.pk, day), 0),
                    day_load.get((tech.pk, day), 0),
                    tech.nom,
                )
            candidates_today = sorted(candidates, key=candidate_score)
            for tech in candidates_today:
                if day.weekday() not in obtenir_jours_autorises(tech):
                    continue
                key = (tech.pk, day)
                if daily_counts.get(key, 0) >= config.max_bi_per_day:
                    continue
                cursor = datetime.combine(day, start_time)
                while cursor.time() < end_time:
                    start = cursor.time()
                    if start < lunch_end and (datetime.combine(day, start) + duration).time() > lunch_start:
                        cursor = datetime.combine(day, lunch_end)
                        continue
                    try:
                        finish = verifier_affectation(tech, bi, day, start, duration)
                    except ValueError:
                        cursor += timedelta(minutes=30)
                        continue
                    with transaction.atomic():
                        passage = PassagePlanifie.objects.create(
                            intervention=bi, technicien=tech, date_prevue=day,
                            heure_debut=start, heure_fin=finish, numero_passage=1,
                            ordre_jour=daily_counts.get((tech.pk, day), 0) + 1,
                            statut='PROPOSE',
                            commentaire=(
                                'Proposition automatique à vérifier par la planificatrice. '
                                'Proximité estimée par commune/code postal, sans calcul de trajet routier. '
                                + (motif_verification_secteur + ' ' if secteur_a_verifier else '')
                                + ('Durée proposée par règle métier : 30 minutes ; modifiable par la planificatrice. ' if duree_proposee_par_regle else '')
                                + 'Validation humaine obligatoire.'
                            ),
                        )
                        HistoriqueModification.objects.create(
                            passage=passage, intervention=bi,
                            numero_bi=bi.numero_twimm,
                            planificatrice_concernee=tech.planificatrice,
                            auteur=tech.planificatrice,
                            type_modification='PROPOSITION_AUTOMATIQUE',
                            nouvelles_valeurs={
                                'technicien': tech.nom, 'date': str(day),
                                'heure_debut': str(start), 'heure_fin': str(finish),
                                'statut': 'PROPOSE',
                                'methode_proximite': 'commune_code_postal_indicatif',
                                'duree_minutes': int(duration.total_seconds() // 60),
                                'duree_proposee_par_regle': duree_proposee_par_regle,
                                'secteur_a_verifier': secteur_a_verifier,
                                'motif_verification_secteur': motif_verification_secteur,
                            },
                            details=(
                                'Créé par le moteur de préplanification. Proximité indicative commune/code postal. '
                                + (motif_verification_secteur + ' ' if secteur_a_verifier else '')
                                + ('Durée de 30 minutes proposée automatiquement selon la règle métier BHP ; donnée Twimm originale non modifiée. ' if duree_proposee_par_regle else '')
                                + 'Validation humaine obligatoire.'
                            ),
                        )
                    active_bi_ids.add(bi.pk)
                    key = (tech.pk, day)
                    daily_counts[key] = daily_counts.get(key, 0) + 1
                    day_load[key] = day_load.get(key, 0) + int(duration.total_seconds() // 60)
                    created.append(passage)
                    placed = True
                    break
                if placed:
                    break
            if placed:
                break
        if not placed:
            skipped.append((bi, 'Aucun créneau trouvé dans la période sélectionnée.'))
    return created, skipped

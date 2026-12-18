from datetime import datetime, time, timedelta

from django.db.models import Q

from twimm_import.models import PassagePlanifie


DEBUT_JOURNEE = time(8, 30)
DEBUT_PAUSE = time(12, 0)
FIN_PAUSE = time(13, 0)
FIN_JOURNEE = time(17, 30)

PAS_RECHERCHE = 30


def est_ferie_france(day):
    """Jours fériés nationaux métropolitains (hors spécificités locales)."""
    import datetime as dt

    def paques(year):
        a = year % 19
        b, c = divmod(year, 100)
        d, e = divmod(b, 4)
        f = (b + 8) // 25
        g = (b - f + 1) // 3
        h = (19 * a + b - d - g + 15) % 30
        i, k = divmod(c, 4)
        l = (32 + 2 * e + 2 * i - h - k) % 7
        m = (a + 11 * h + 22 * l) // 451
        month = (h + l - 7 * m + 114) // 31
        day_number = ((h + l - 7 * m + 114) % 31) + 1
        return dt.date(year, month, day_number)

    easter = paques(day.year)
    fixed = {(1, 1), (5, 1), (5, 8), (7, 14), (8, 15), (11, 1), (11, 11), (12, 25)}
    movable = {easter + dt.timedelta(days=n) for n in (1, 39, 50)}
    national_holiday = (day.month, day.day) in fixed or day in movable
    try:
        from dashboard.models import NonWorkingDay
        custom_holiday = NonWorkingDay.objects.filter(date=day).exists()
    except Exception:
        custom_holiday = False
    return national_holiday or custom_holiday


def _planning_config():
    try:
        from dashboard.models import PlanningSettings
        return PlanningSettings.current()
    except Exception:
        return None


def _work_times():
    config = _planning_config()
    if config is None:
        return DEBUT_JOURNEE, DEBUT_PAUSE, FIN_PAUSE, FIN_JOURNEE
    return config.workday_start, config.lunch_start, config.lunch_end, config.workday_end


def calculer_duree(intervention):
    duree = (
        intervention.duree_corrigee
        or intervention.duree_prevue
    )

    try:
        valeur = datetime.strptime(duree.strip(), "%H:%M:%S")
    except (ValueError, AttributeError):
        raise ValueError(
            "La durée de cette BI est invalide. "
            "Veuillez renseigner une durée corrigée."
        )

    minutes = valeur.hour * 60 + valeur.minute

    if minutes <= 0:
        raise ValueError(
            "La durée de cette BI doit être supérieure à zéro."
        )

    return timedelta(minutes=minutes)


def obtenir_jours_autorises(technicien):
    jours = technicien.jours_travail

    config = _planning_config()
    saturday_allowed = bool(config and config.include_saturday)
    if not jours:
        return [0, 1, 2, 3, 4, 5] if saturday_allowed else [0, 1, 2, 3, 4]

    correspondances = {
        "lundi": 0,
        "mardi": 1,
        "mercredi": 2,
        "jeudi": 3,
        "vendredi": 4,
        "samedi": 5,
        "dimanche": 6,
    }

    jours_autorises = [
        correspondances.get(str(jour).lower())
        for jour in jours
    ]

    if None in jours_autorises:
        raise ValueError(
            "Les jours de travail du technicien "
            "contiennent une valeur inconnue."
        )
    if not saturday_allowed:
        jours_autorises = [jour for jour in jours_autorises if jour != 5]
    return jours_autorises


def verifier_affectation(
    technicien,
    intervention,
    date_prevue,
    heure_debut,
    duree,
    passage_a_exclure=None,
):
    jours_autorises = obtenir_jours_autorises(technicien)

    if est_ferie_france(date_prevue):
        raise ValueError("Aucune intervention ne peut être planifiée un jour férié national.")

    if date_prevue.weekday() not in jours_autorises:
        raise ValueError(
            "Le technicien ne travaille pas ce jour-là."
        )

    debut_journee, debut_pause, fin_pause, fin_journee_config = _work_times()
    if heure_debut < debut_journee:
        raise ValueError(f"La journée commence à {debut_journee.strftime('%Hh%M')}.")

    if heure_debut >= fin_journee_config:
        raise ValueError("L'intervention commence trop tard.")

    debut = datetime.combine(date_prevue, heure_debut)
    fin = debut + duree

    debut_pause = datetime.combine(date_prevue, debut_pause)
    fin_pause = datetime.combine(date_prevue, fin_pause)
    fin_journee = datetime.combine(date_prevue, fin_journee_config)

    if debut < fin_pause and fin > debut_pause:
        raise ValueError(
            "L'intervention chevauche la pause déjeuner (12h–13h)."
        )

    if fin > fin_journee:
        raise ValueError("L'intervention dépasse 17h30.")

    passages_jour = PassagePlanifie.objects.filter(
        technicien=technicien,
        date_prevue=date_prevue,
    ).exclude(statut__in=["ANNULE", "REPORTE"])
    if passage_a_exclure is not None:
        passages_jour = passages_jour.exclude(pk=passage_a_exclure.pk)

    config = _planning_config()
    if config and passages_jour.count() >= config.max_bi_per_day:
        raise ValueError(
            f"Le maximum de {config.max_bi_per_day} BI par jour est atteint."
        )

    conflits = passages_jour.filter(
        heure_debut__lt=fin.time(),
        heure_fin__gt=heure_debut,
    )

    if conflits.exists():
        raise ValueError(
            "Ce technicien possède déjà une intervention "
            "sur ce créneau."
        )

    return fin.time()


def rechercher_creneaux_disponibles(
    technicien,
    date_prevue,
    duree,
    passage_a_exclure=None,
    limite=5,
):
    jours_autorises = obtenir_jours_autorises(technicien)

    if est_ferie_france(date_prevue):
        raise ValueError("Aucune intervention ne peut être planifiée un jour férié national.")

    if date_prevue.weekday() not in jours_autorises:
        return []

    propositions = []
    debut_journee, _, _, fin_journee = _work_times()
    heure_actuelle = datetime.combine(date_prevue, debut_journee)

    while heure_actuelle.time() < fin_journee:
        heure_debut = heure_actuelle.time()

        try:
            heure_fin = verifier_affectation(
                technicien=technicien,
                intervention=None,
                date_prevue=date_prevue,
                heure_debut=heure_debut,
                duree=duree,
                passage_a_exclure=passage_a_exclure,
            )

            propositions.append({
                "date": date_prevue,
                "heure_debut": heure_debut,
                "heure_fin": heure_fin,
                "technicien": technicien,
            })

            if len(propositions) >= limite:
                break

        except ValueError:
            pass

        heure_actuelle += timedelta(minutes=PAS_RECHERCHE)

    return propositions


def rechercher_creneaux_plusieurs_jours(
    technicien,
    date_debut,
    duree,
    nombre_jours=5,
    passage_a_exclure=None,
    limite=10,
):
    propositions = []
    jour_courant = date_debut
    jours_examines = 0

    while jours_examines < nombre_jours and len(propositions) < limite:
        if jour_courant.weekday() in obtenir_jours_autorises(technicien):
            disponibles = rechercher_creneaux_disponibles(
                technicien=technicien,
                date_prevue=jour_courant,
                duree=duree,
                passage_a_exclure=passage_a_exclure,
                limite=limite - len(propositions),
            )

            propositions.extend(disponibles)
            jours_examines += 1

        jour_courant += timedelta(days=1)

    return propositions

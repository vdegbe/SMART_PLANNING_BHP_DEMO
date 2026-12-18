
from django.contrib.auth.decorators import user_passes_test
from django.core.paginator import Paginator
from django.db.models import Sum
from django.shortcuts import render
from django.utils.dateparse import parse_date

from twimm_import.models import ImportHistory


def administrateur_requis(user):
    return (
        user.is_authenticated
        and (user.is_staff or user.is_superuser)
    )


@user_passes_test(administrateur_requis)
def historique_imports(request):

    imports = ImportHistory.objects.all().order_by("-imported_at")

    recherche = request.GET.get("q", "").strip()
    date_debut = request.GET.get("date_debut", "").strip()
    date_fin = request.GET.get("date_fin", "").strip()

    if recherche:
        imports = imports.filter(filename__icontains=recherche)

    date_debut_valide = parse_date(date_debut) if date_debut else None
    date_fin_valide = parse_date(date_fin) if date_fin else None

    if date_debut_valide:
        imports = imports.filter(
            imported_at__date__gte=date_debut_valide
        )

    if date_fin_valide:
        imports = imports.filter(
            imported_at__date__lte=date_fin_valide
        )

    statistiques = imports.aggregate(
        total_lignes=Sum("total_rows"),
        nouveaux_bi=Sum("new_rows"),
        bi_mis_a_jour=Sum("updated_rows"),
        doublons=Sum("duplicate_rows"),
        erreurs=Sum("error_rows"),
    )

    for cle, valeur in statistiques.items():
        statistiques[cle] = valeur or 0

    paginator = Paginator(imports, 20)
    page_obj = paginator.get_page(request.GET.get("page"))

    context = {
        "imports": page_obj.object_list,
        "page_obj": page_obj,
        "recherche": recherche,
        "date_debut": date_debut,
        "date_fin": date_fin,
        "nombre_imports": paginator.count,
        "statistiques": statistiques,
    }

    return render(
        request,
        "dashboard/admin_import_history.html",
        context
    )


@user_passes_test(administrateur_requis)
def statistiques(request):
    import json

    from django.contrib.auth.models import User
    from django.db.models import Count, Q
    from django.db.models.functions import TruncMonth

    from twimm_import.models import (
        Intervention,
        PassagePlanifie,
        Technicien,
        ImportHistory,
    )

    # -------------------------------------------------
    # 1. Indicateurs gÃ©nÃ©raux des interventions
    # -------------------------------------------------
    total_bi = Intervention.objects.count()

    statuts_bi = []
    for code, libelle in Intervention.STATUTS_INTERNES:
        nombre = Intervention.objects.filter(
            statut_interne=code
        ).count()

        statuts_bi.append({
            "label": libelle,
            "nombre": nombre,
            "code": code,
        })

    nombre_planifiees = Intervention.objects.filter(
        statut_interne__in=["PLANIFIE", "EN_COURS", "TERMINE"]
    ).count()

    nombre_terminees = Intervention.objects.filter(
        statut_interne="TERMINE"
    ).count()

    nombre_bloquees = Intervention.objects.filter(
        statut_interne="BLOQUE"
    ).count()

    def pourcentage(nombre, total):
        if not total:
            return 0
        return round(nombre * 100 / total, 1)

    taux_planification = pourcentage(nombre_planifiees, total_bi)
    taux_realisation = pourcentage(nombre_terminees, total_bi)
    taux_blocage = pourcentage(nombre_bloquees, total_bi)

    # -------------------------------------------------
    # 2. RÃ©partition des passages
    # -------------------------------------------------
    statuts_passages = []

    for code, libelle in PassagePlanifie.STATUTS:
        nombre = PassagePlanifie.objects.filter(
            statut=code
        ).count()

        statuts_passages.append({
            "label": libelle,
            "nombre": nombre,
        })

    total_passages = PassagePlanifie.objects.count()

    # -------------------------------------------------
    # 3. ActivitÃ© par technicien
    # On compte les BI distinctes, pas les passages.
    # -------------------------------------------------
    techniciens = (
        Technicien.objects
        .filter(actif=True)
        .annotate(
            total_bi=Count(
                "passages_planifies__intervention",
                filter=Q(
                    passages_planifies__statut__in=[
                        "PROPOSE", "VALIDE", "REALISE"
                    ]
                ),
                distinct=True,
            )
        )
        .order_by("-total_bi", "nom")[:10]
    )

    labels_techniciens = [t.nom for t in techniciens]
    valeurs_techniciens = [t.total_bi for t in techniciens]

    # -------------------------------------------------
    # 4. ActivitÃ© par planificatrice
    # -------------------------------------------------
    planificatrices = (
        User.objects
        .filter(techniciens__actif=True)
        .annotate(
            total_bi=Count(
                "techniciens__passages_planifies__intervention",
                filter=Q(
                    techniciens__passages_planifies__statut__in=[
                        "PROPOSE", "VALIDE", "REALISE"
                    ]
                ),
                distinct=True,
            )
        )
        .order_by("-total_bi", "username")
        .distinct()
    )

    labels_planificatrices = [
        p.get_full_name() or p.username
        for p in planificatrices
    ]
    valeurs_planificatrices = [
        p.total_bi for p in planificatrices
    ]

    # -------------------------------------------------
    # 5. Ã‰volution mensuelle des imports
    # -------------------------------------------------
    imports_mensuels = (
        ImportHistory.objects
        .annotate(mois=TruncMonth("imported_at"))
        .values("mois")
        .annotate(
            total_lignes=Count("id")
        )
        .order_by("mois")
    )

    labels_mois = [
        ligne["mois"].strftime("%m/%Y")
        for ligne in imports_mensuels
        if ligne["mois"]
    ]

    valeurs_imports = [
        ligne["total_lignes"]
        for ligne in imports_mensuels
        if ligne["mois"]
    ]

    # -------------------------------------------------
    # 6. DonnÃ©es envoyÃ©es aux graphiques
    # -------------------------------------------------
    context = {
        "total_bi": total_bi,
        "total_passages": total_passages,
        "nombre_planifiees": nombre_planifiees,
        "nombre_terminees": nombre_terminees,
        "nombre_bloquees": nombre_bloquees,
        "taux_planification": taux_planification,
        "taux_realisation": taux_realisation,
        "taux_blocage": taux_blocage,

        "statuts_bi_json": statuts_bi,
        "statuts_passages_json": statuts_passages,
        "techniciens_labels_json": labels_techniciens,
        "techniciens_valeurs_json": valeurs_techniciens,
        "planificatrices_labels_json": labels_planificatrices,
        "planificatrices_valeurs_json": valeurs_planificatrices,
        "mois_labels_json": labels_mois,
        "imports_valeurs_json": valeurs_imports,
    }

    return render(
        request,
        "dashboard/admin_statistics.html",
        context,
    )


# -------------------------------------------------
# GESTION DES PLANIFICATRICES
# -------------------------------------------------

@user_passes_test(administrateur_requis)
def liste_planificatrices(request):
    from django.contrib.auth.models import User
    from django.db.models import Count

    planificatrices = (
        User.objects
        .filter(groups__name="Planificatrices")
        .annotate(
            nombre_techniciens=Count(
                "techniciens",
                distinct=True
            )
        )
        .order_by("first_name", "username")
        .distinct()
    )

    return render(
        request,
        "dashboard/planificatrices.html",
        {"planificatrices": planificatrices}
    )


# -------------------------------------------------
# GESTION DES SECTEURS ET ZONES
# -------------------------------------------------

@user_passes_test(administrateur_requis)
def secteurs_zones(request):
    from django.contrib.auth.models import User
    from twimm_import.models import Technicien

    techniciens = Technicien.objects.select_related(
        "planificatrice"
    ).order_by("nom")

    planificatrice_id = request.GET.get("planificatrice", "").strip()

    if planificatrice_id:
        if planificatrice_id.isdigit():
            techniciens = techniciens.filter(
                planificatrice_id=int(planificatrice_id)
            )

    planificatrices = User.objects.filter(
        groups__name="Planificatrices"
    ).order_by("first_name", "username").distinct()

    return render(
        request,
        "dashboard/secteurs_zones.html",
        {
            "techniciens": techniciens,
            "planificatrices": planificatrices,
            "planificatrice_selectionnee": planificatrice_id,
        }
    )


@user_passes_test(administrateur_requis)
def parametres(request):
    return render(request, "dashboard/admin_settings.html")

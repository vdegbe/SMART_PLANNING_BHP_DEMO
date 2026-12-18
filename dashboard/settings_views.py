import csv
from datetime import datetime

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import user_passes_test
from django.contrib.auth.models import Group
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from twimm_import.models import (
    Intervention, PassagePlanifie, Competence, Technicien, ImportHistory
)
from .models import (
    PlanningSettings, InterventionTypeRule, DepartmentReference,
    GeographicSector, CommuneReference, AbsenceReason, NonWorkingDay,
    PlannerReplacement, SettingsActionLog,
)
from .settings_forms import (
    PlanningSettingsForm, InterventionTypeRuleForm, DepartmentReferenceForm,
    GeographicSectorForm, CommuneReferenceForm, AbsenceReasonForm,
    NonWorkingDayForm, AccountForm, PlannerReplacementForm,
)

User = get_user_model()


def _is_admin(user):
    return user.is_authenticated and (user.is_superuser or user.is_staff)


def _log(request, action, object_type="", details=""):
    SettingsActionLog.objects.create(
        actor=request.user, action=action,
        object_type=object_type, details=details
    )


@user_passes_test(_is_admin)
def settings_home(request):
    context = {
        "users_count": User.objects.count(),
        "rules_count": InterventionTypeRule.objects.count(),
        "departments_count": DepartmentReference.objects.count(),
        "sectors_count": GeographicSector.objects.count(),
        "communes_count": CommuneReference.objects.count(),
        "imports_count": ImportHistory.objects.count(),
        "technicians_count": Technicien.objects.count(),
    }
    return render(request, "dashboard/settings_home.html", context)


@user_passes_test(_is_admin)
def settings_accounts(request):
    account_form = AccountForm()
    replacement_form = PlannerReplacementForm()
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "create_account":
            account_form = AccountForm(request.POST)
            if account_form.is_valid():
                user = account_form.save()
                _log(request, "CREATION_COMPTE", "Utilisateur", user.username)
                messages.success(request, f"Le compte {user.username} a été créé.")
                return redirect("settings_accounts")
        elif action == "create_replacement":
            replacement_form = PlannerReplacementForm(request.POST)
            if replacement_form.is_valid():
                obj = replacement_form.save()
                _log(request, "REMPLACEMENT_CREE", "Planificatrice", str(obj))
                messages.success(request, "Le remplacement a été enregistré.")
                return redirect("settings_accounts")

    context = {
        "account_form": account_form,
        "replacement_form": replacement_form,
        "users": User.objects.prefetch_related("groups").order_by("username"),
        "replacements": PlannerReplacement.objects.select_related(
            "absent_planner", "replacement_planner"
        ),
        "logs": SettingsActionLog.objects.select_related("actor")[:30],
    }
    return render(request, "dashboard/settings_accounts.html", context)


@user_passes_test(_is_admin)
@require_POST
def settings_toggle_user(request, pk):
    user = get_object_or_404(User, pk=pk)
    if user.pk == request.user.pk:
        messages.error(request, "Vous ne pouvez pas désactiver votre propre compte.")
    elif user.is_superuser:
        messages.error(request, "La désactivation d'un superutilisateur doit être faite depuis l'administration Django.")
    else:
        user.is_active = not user.is_active
        user.save(update_fields=["is_active"])
        _log(request, "ACTIVATION_COMPTE" if user.is_active else "DESACTIVATION_COMPTE",
             "Utilisateur", user.username)
        messages.success(request, f"Compte {user.username} mis à jour.")
    return redirect("settings_accounts")


@user_passes_test(_is_admin)
def settings_rules(request):
    form = InterventionTypeRuleForm()
    if request.method == "POST" and request.POST.get("action") == "add_rule":
        form = InterventionTypeRuleForm(request.POST)
        if form.is_valid():
            rule = form.save()
            _log(request, "REGLE_INTERVENTION_CREEE", "Type intervention", rule.name)
            messages.success(request, "La règle d'intervention a été ajoutée.")
            return redirect("settings_rules")
    return render(request, "dashboard/settings_rules.html", {
        "form": form,
        "rules": InterventionTypeRule.objects.all(),
    })


@user_passes_test(_is_admin)
@require_POST
def settings_delete_rule(request, pk):
    rule = get_object_or_404(InterventionTypeRule, pk=pk)
    name = rule.name
    rule.delete()
    _log(request, "REGLE_INTERVENTION_SUPPRIMEE", "Type intervention", name)
    messages.success(request, "La règle a été supprimée.")
    return redirect("settings_rules")


@user_passes_test(_is_admin)
def settings_references(request):
    from django import forms as django_forms

    class CompetenceForm(django_forms.ModelForm):
        class Meta:
            model = Competence
            fields = ["nom", "description", "actif"]

    form_classes = {
        "department": DepartmentReferenceForm,
        "sector": GeographicSectorForm,
        "commune": CommuneReferenceForm,
        "absence": AbsenceReasonForm,
        "holiday": NonWorkingDayForm,
        "competence": CompetenceForm,
    }
    forms = {key: cls(prefix=key) for key, cls in form_classes.items()}

    if request.method == "POST":
        key = request.POST.get("form_type")
        cls = form_classes.get(key)
        if cls:
            form = cls(request.POST, prefix=key)
            if form.is_valid():
                obj = form.save()
                forms[key] = cls(prefix=key)
                _log(request, "REFERENTIEL_AJOUTE", key, str(obj))
                messages.success(request, f"Élément ajouté : {obj}.")
                return redirect("settings_references")
            forms[key] = form

    context = {
        "forms": forms,
        "departments": DepartmentReference.objects.all(),
        "sectors": GeographicSector.objects.select_related("department", "planificatrice"),
        "communes": CommuneReference.objects.select_related("department", "sector"),
        "absence_reasons": AbsenceReason.objects.all(),
        "holidays": NonWorkingDay.objects.all(),
        "competences": Competence.objects.all(),
    }
    return render(request, "dashboard/settings_references.html", context)


@user_passes_test(_is_admin)
@require_POST
def settings_delete_reference(request, kind, pk):
    model_map = {
        "department": DepartmentReference,
        "sector": GeographicSector,
        "commune": CommuneReference,
        "absence": AbsenceReason,
        "holiday": NonWorkingDay,
        "competence": Competence,
    }
    model = model_map.get(kind)
    if model is None:
        messages.error(request, "Type de référence inconnu.")
        return redirect("settings_references")
    obj = get_object_or_404(model, pk=pk)
    label = str(obj)
    try:
        obj.delete()
        _log(request, "REFERENTIEL_SUPPRIME", kind, label)
        messages.success(request, f"Élément supprimé : {label}.")
    except Exception:
        messages.error(request, "Suppression impossible : cet élément est probablement utilisé.")
    return redirect("settings_references")


@user_passes_test(_is_admin)
def settings_engine(request):
    settings_obj = PlanningSettings.current()
    form = PlanningSettingsForm(request.POST or None, instance=settings_obj)
    if request.method == "POST" and form.is_valid():
        form.save()
        _log(request, "PARAMETRES_MOTEUR_MODIFIES", "PlanningSettings",
             "Configuration générale de planification mise à jour.")
        messages.success(request, "Les paramètres du moteur ont été enregistrés.")
        return redirect("settings_engine")
    return render(request, "dashboard/settings_engine.html", {"form": form})


@user_passes_test(_is_admin)
def settings_import_export(request):
    return render(request, "dashboard/settings_import_export.html", {
        "interventions_count": Intervention.objects.count(),
        "passages_count": PassagePlanifie.objects.count(),
        "imports_count": ImportHistory.objects.count(),
    })


@user_passes_test(_is_admin)
def export_interventions_csv(request):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="smart_planning_interventions.csv"'
    response.write("\ufeff")
    writer = csv.writer(response, delimiter=";")
    writer.writerow(["N° BI", "Type", "Client", "Adresse", "Code postal", "Ville",
                     "Date création", "Statut Twimm", "Statut interne", "Contraintes"])
    for bi in Intervention.objects.all().order_by("numero_twimm").iterator():
        writer.writerow([bi.numero_twimm, bi.type_intervention, bi.client, bi.adresse,
                         bi.code_postal, bi.ville, bi.date_creation, bi.statut_twimm,
                         bi.get_statut_interne_display(), bi.contraintes])
    _log(request, "EXPORT_INTERVENTIONS", "CSV", "Export complet des interventions.")
    return response


@user_passes_test(_is_admin)
def export_passages_csv(request):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="smart_planning_planning.csv"'
    response.write("\ufeff")
    writer = csv.writer(response, delimiter=";")
    writer.writerow(["N° BI", "Technicien", "Planificatrice", "Date", "Début",
                     "Fin", "Passage", "Statut"])
    qs = PassagePlanifie.objects.select_related(
        "intervention", "technicien", "technicien__planificatrice"
    ).order_by("date_prevue", "ordre_jour")
    for p in qs.iterator():
        writer.writerow([
            p.intervention.numero_twimm,
            p.technicien.nom if p.technicien else "",
            (p.technicien.planificatrice.get_full_name() or p.technicien.planificatrice.username)
            if p.technicien and p.technicien.planificatrice else "",
            p.date_prevue, p.heure_debut, p.heure_fin, p.numero_passage,
            p.get_statut_display(),
        ])
    _log(request, "EXPORT_PLANNING", "CSV", "Export des passages planifiés.")
    return response

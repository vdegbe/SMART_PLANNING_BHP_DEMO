from datetime import date

from django.contrib import messages
from django.contrib.auth.decorators import user_passes_test
from django.shortcuts import render, redirect
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from twimm_import.models import Intervention, Technicien
from twimm_import.automatic_planning import generer_propositions


def peut_planifier(user):
    return user.is_authenticated and (
        user.is_superuser or user.groups.filter(name='Planificatrices').exists()
    )


@user_passes_test(peut_planifier)
@require_http_methods(['GET', 'POST'])
def moteur_automatique(request):
    if request.user.is_superuser:
        techniciens = Technicien.objects.filter(actif=True).select_related('planificatrice')
        interventions = Intervention.objects.filter(statut_interne='A_PLANIFIER')
    else:
        techniciens = Technicien.objects.filter(actif=True, planificatrice=request.user).select_related('planificatrice')
        interventions = Intervention.objects.filter(statut_interne='A_PLANIFIER')

    resultats = None
    if request.method == 'POST':
        raw_date = request.POST.get('date_debut', '')
        raw_horizon = request.POST.get('horizon', '20')
        try:
            date_debut = date.fromisoformat(raw_date) if raw_date else timezone.localdate()
            horizon = int(raw_horizon)
            if horizon < 1 or horizon > 60:
                raise ValueError
        except ValueError:
            messages.error(request, 'Date ou période invalide. Choisissez une période de 1 à 60 jours.')
            return redirect('moteur_automatique')

        created, skipped = generer_propositions(interventions.order_by('date_creation'), techniciens, date_debut, horizon)
        resultats = {'created': created, 'skipped': skipped}
        if created:
            messages.success(request, f'{len(created)} proposition(s) créée(s). Elles restent en attente de validation humaine.')
        else:
            messages.warning(request, 'Aucune proposition n’a été créée. Consultez les motifs ci-dessous.')

    context = {
        'total_bi': interventions.count(),
        'total_techniciens': techniciens.count(),
        'date_du_jour': timezone.localdate().isoformat(),
        'resultats': resultats,
    }
    return render(request, 'dashboard/moteur_automatique.html', context)

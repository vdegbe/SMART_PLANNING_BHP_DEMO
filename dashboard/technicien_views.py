from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import user_passes_test
from django.contrib import messages

from twimm_import.models import Technicien
from twimm_import.forms import TechnicienForm


def gestion_techniciens_autorisee(user):
    return (
        user.is_authenticated
        and (
            user.is_superuser
            or user.groups.filter(name='Planificatrices').exists()
        )
    )


def techniciens_accessibles(user):
    techniciens = Technicien.objects.select_related(
        'planificatrice'
    )

    if user.is_superuser:
        return techniciens

    return techniciens.filter(planificatrice=user)


@user_passes_test(gestion_techniciens_autorisee)
def liste_techniciens(request):
    techniciens = techniciens_accessibles(request.user).order_by('nom')

    return render(
        request,
        'dashboard/techniciens.html',
        {'techniciens': techniciens}
    )


@user_passes_test(gestion_techniciens_autorisee)
def ajouter_technicien(request):
    if request.method == 'POST':
        form = TechnicienForm(request.POST, user=request.user)

        if form.is_valid():
            form.save()
            messages.success(request, "Technicien ajouté avec succès.")
            return redirect('liste_techniciens')
    else:
        form = TechnicienForm(user=request.user)

    return render(
        request,
        'dashboard/technicien_form.html',
        {'form': form, 'titre': 'Ajouter un technicien'}
    )


@user_passes_test(gestion_techniciens_autorisee)
def modifier_technicien(request, pk):
    technicien = get_object_or_404(
        techniciens_accessibles(request.user),
        pk=pk
    )

    if request.method == 'POST':
        form = TechnicienForm(
            request.POST,
            instance=technicien,
            user=request.user
        )

        if form.is_valid():
            form.save()
            messages.success(request, "Technicien modifié avec succès.")
            return redirect('liste_techniciens')
    else:
        form = TechnicienForm(
            instance=technicien,
            user=request.user
        )

    return render(
        request,
        'dashboard/technicien_form.html',
        {
            'form': form,
            'titre': 'Modifier un technicien',
            'technicien': technicien
        }
    )

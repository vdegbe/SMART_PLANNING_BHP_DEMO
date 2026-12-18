from datetime import timedelta
from types import SimpleNamespace

from django.test import SimpleTestCase

from .planning_services import calculer_duree, obtenir_jours_autorises


class PlanningServiceTests(SimpleTestCase):
    def test_calculer_duree_hh_mm_ss(self):
        intervention = SimpleNamespace(duree_corrigee='', duree_prevue='01:30:00')
        self.assertEqual(calculer_duree(intervention), timedelta(minutes=90))

    def test_duree_corrigee_prioritaire(self):
        intervention = SimpleNamespace(duree_corrigee='00:45:00', duree_prevue='01:30:00')
        self.assertEqual(calculer_duree(intervention), timedelta(minutes=45))

    def test_duree_nulle_refusee(self):
        intervention = SimpleNamespace(duree_corrigee='', duree_prevue='00:00:00')
        with self.assertRaises(ValueError):
            calculer_duree(intervention)

    def test_jours_par_defaut_lundi_vendredi(self):
        technicien = SimpleNamespace(jours_travail=[])
        self.assertEqual(obtenir_jours_autorises(technicien), [0, 1, 2, 3, 4])

    def test_jours_personnalises(self):
        technicien = SimpleNamespace(jours_travail=['lundi', 'mercredi', 'vendredi'])
        self.assertEqual(obtenir_jours_autorises(technicien), [0, 2, 4])

    def test_jour_inconnu_refuse(self):
        technicien = SimpleNamespace(jours_travail=['jour inconnu'])
        with self.assertRaises(ValueError):
            obtenir_jours_autorises(technicien)

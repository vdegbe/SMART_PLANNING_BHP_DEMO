from django.test import SimpleTestCase
from django.urls import reverse, resolve


class DashboardRouteTests(SimpleTestCase):
    def test_route_moteur_automatique_disponible(self):
        match = resolve('/planning/automatique/')
        self.assertEqual(match.url_name, 'moteur_automatique')

    def test_routes_principales_resolues(self):
        self.assertEqual(reverse('home'), '/')
        self.assertEqual(reverse('liste_interventions'), '/interventions/')
        self.assertEqual(reverse('planning'), '/planning/')

import hashlib
import logging
import math

import requests

from django.conf import settings
from django.core.cache import cache


logger = logging.getLogger(__name__)

ORS_BASE_URL = "https://api.heigit.org/openrouteservice"
PELIAS_BASE_URL = "https://api.heigit.org/pelias/v1"
ORS_TIMEOUT = 15
CACHE_TIMEOUT = 60 * 60 * 24  # 24 heures


def _cle_cache(prefix, valeur):
    """Construit une clé de cache courte et stable."""
    contenu = str(valeur).encode("utf-8")
    empreinte = hashlib.sha256(contenu).hexdigest()
    return f"smart_planning:{prefix}:{empreinte}"


def _verifier_coordonnees(latitude, longitude):
    """Vérifie les coordonnées GPS."""
    try:
        latitude = float(latitude)
        longitude = float(longitude)
    except (TypeError, ValueError):
        raise ValueError("Coordonnées GPS invalides.")

    if not (-90 <= latitude <= 90):
        raise ValueError("Latitude invalide.")

    if not (-180 <= longitude <= 180):
        raise ValueError("Longitude invalide.")

    return latitude, longitude


def obtenir_cache_trajet(depart, arrivee):
    """Récupère un trajet déjà calculé."""
    cle = _cle_cache("trajet", (depart, arrivee))
    return cache.get(cle)


def _enregistrer_cache_trajet(depart, arrivee, resultat):
    cle = _cle_cache("trajet", (depart, arrivee))
    cache.set(cle, resultat, CACHE_TIMEOUT)


def geocoder_adresse(adresse, pays="France"):
    """
    Transforme une adresse en coordonnées GPS avec OpenRouteService.

    Retour :
    {
        "latitude": ...,
        "longitude": ...,
        "adresse": ...
    }
    """
    if not adresse or not str(adresse).strip():
        return None

    adresse_complete = f"{adresse}, {pays}"
    cle = _cle_cache("geocodage", adresse_complete)

    resultat_cache = cache.get(cle)
    if resultat_cache is not None:
        return resultat_cache

    api_key = getattr(settings, "OPENROUTESERVICE_API_KEY", "")

    if not api_key:
        logger.warning("Clé OpenRouteService absente.")
        return None

    try:
        reponse = requests.get(
            f"{PELIAS_BASE_URL}/search",
            params={
                "api_key": api_key,
                "text": adresse_complete,
                "size": 1,
            },
            timeout=ORS_TIMEOUT,
        )
        reponse.raise_for_status()

        donnees = reponse.json()
        features = donnees.get("features", [])

        if not features:
            return None

        coordonnees = features[0]["geometry"]["coordinates"]

        resultat = {
            "longitude": float(coordonnees[0]),
            "latitude": float(coordonnees[1]),
            "adresse": features[0]["properties"].get(
                "label", adresse_complete
            ),
        }

        cache.set(cle, resultat, CACHE_TIMEOUT)
        return resultat

    except (requests.RequestException, ValueError, KeyError, TypeError):
        logger.exception("Erreur pendant le géocodage.")
        return None


def estimation_secours(depart, arrivee):
    """
    Estimation approximative par distance à vol d'oiseau.

    Cette estimation n'est PAS un temps de trajet routier réel.
    """
    lat1, lon1 = _verifier_coordonnees(*depart)
    lat2, lon2 = _verifier_coordonnees(*arrivee)

    rayon_terre_km = 6371

    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)

    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2) ** 2
        + math.cos(phi1)
        * math.cos(phi2)
        * math.sin(delta_lambda / 2) ** 2
    )

    distance_vol_oiseau = (
        rayon_terre_km * 2 * math.atan2(
            math.sqrt(a), math.sqrt(1 - a)
        )
    )

    # Approximation volontairement prudente :
    # détour estimé et vitesse moyenne de 30 km/h.
    distance_estimee = distance_vol_oiseau * 1.35
    duree_minutes = (distance_estimee / 30) * 60

    return {
        "distance_km": round(distance_estimee, 2),
        "duree_minutes": round(duree_minutes, 1),
        "source": "estimation_secours",
        "fiable": False,
    }


def calculer_trajet(depart, arrivee, utiliser_cache=True):
    """
    Calcule un trajet routier entre deux coordonnées GPS.

    depart et arrivee :
        (latitude, longitude)

    Retourne la distance et la durée du trajet.
    """
    depart = _verifier_coordonnees(*depart)
    arrivee = _verifier_coordonnees(*arrivee)

    if depart == arrivee:
        return {
            "distance_km": 0.0,
            "duree_minutes": 0.0,
            "source": "identique",
            "fiable": True,
        }

    if utiliser_cache:
        resultat_cache = obtenir_cache_trajet(depart, arrivee)
        if resultat_cache is not None:
            resultat = dict(resultat_cache)
            resultat["source"] = "cache"
            return resultat

    api_key = getattr(settings, "OPENROUTESERVICE_API_KEY", "")

    if not api_key:
        resultat = estimation_secours(depart, arrivee)
        resultat["erreur"] = "Clé API absente."
        return resultat

    try:
        reponse = requests.post(
            f"{ORS_BASE_URL}/v2/directions/driving-car",
            headers={
                "Authorization": api_key,
                "Content-Type": "application/json",
            },
            json={
                "coordinates": [
                    [depart[1], depart[0]],
                    [arrivee[1], arrivee[0]],
                ]
            },
            timeout=ORS_TIMEOUT,
        )
        reponse.raise_for_status()

        donnees = reponse.json()
        resume = donnees["routes"][0]["summary"]

        resultat = {
            "distance_km": round(resume["distance"] / 1000, 2),
            "duree_minutes": round(resume["duration"] / 60, 1),
            "source": "openrouteservice",
            "fiable": True,
        }

        _enregistrer_cache_trajet(depart, arrivee, resultat)

        return resultat

    except (requests.RequestException, KeyError, IndexError, TypeError, ValueError):
        logger.exception("Erreur pendant le calcul du trajet.")

        resultat = estimation_secours(depart, arrivee)
        resultat["erreur"] = "Calcul routier indisponible."
        return resultat



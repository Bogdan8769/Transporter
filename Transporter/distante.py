"""Cautarea adreselor pe harta si calculul distantelor rutiere."""
import math
import requests

# Pastram in memorie distantele deja calculate ca sa nu interogam internetul de 2 ori
CACHE_DISTANTE = {}


def gaseste_coordonate_adresa(adresa_text):
    """Transforma o adresa scrisa (ex: 'Bd. Unirii 14') in [latitudine, longitudine, nume]."""
    nume_curat = adresa_text.strip().title()
    adresa_completa = adresa_text
    if "baia mare" not in adresa_text.lower() and "maramures" not in adresa_text.lower():
        adresa_completa = f"{adresa_text}, Baia Mare, Maramureș, România"
    else:
        adresa_completa = f"{adresa_text}, Maramureș, România"

    # 1. Incercam cu ArcGIS (gratuit, gaseste bine numerele de strada)
    try:
        url = "https://geocode.arcgis.com/arcgis/rest/services/World/GeocodeServer/findAddressCandidates"
        parametri = {"SingleLine": adresa_completa, "countryCode": "ROU", "maxLocations": 1, "f": "json"}
        raspuns = requests.get(url, params=parametri, timeout=4).json()
        candidati = raspuns.get("candidates", [])
        if candidati:
            loc = candidati[0]["location"]
            return [float(loc["y"]), float(loc["x"]), nume_curat]
    except Exception:
        pass

    # 2. Rezerva: OpenStreetMap (Nominatim)
    try:
        url = "https://nominatim.openstreetmap.org/search"
        parametri = {"q": adresa_completa, "format": "json", "limit": 1}
        antet = {"User-Agent": "TransporterProiectFacultate/1.0"}
        raspuns = requests.get(url, params=parametri, headers=antet, timeout=4).json()
        if raspuns:
            return [float(raspuns[0]["lat"]), float(raspuns[0]["lon"]), nume_curat]
    except Exception:
        pass

    return None


def distanta_haversine_km(p1, p2):
    """Formula matematica pentru distanta in linie dreapta (km) intre doua coordonate GPS."""
    r = 6371.0
    lat1, lon1 = p1[0], p1[1]
    lat2, lon2 = p2[0], p2[1]
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) ** 2
         + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2)
    return 2 * r * math.asin(math.sqrt(a))


def calculeaza_distanta_km(p1, p2):
    """Calculeaza distanta pe sosea (in km) intre doua puncte folosind OSRM."""
    if p1[0] == p2[0] and p1[1] == p2[1]:
        return 0.0

    cheie = (round(p1[0], 5), round(p1[1], 5), round(p2[0], 5), round(p2[1], 5))
    if cheie in CACHE_DISTANTE:
        return CACHE_DISTANTE[cheie]

    distanta_km = None
    try:
        url = f"http://router.project-osrm.org/route/v1/driving/{p1[1]},{p1[0]};{p2[1]},{p2[0]}?overview=false"
        date = requests.get(url, timeout=3).json()
        if date.get("code") == "Ok":
            distanta_km = date["routes"][0]["distance"] / 1000.0
    except Exception:
        pass

    # Daca nu merge internetul, folosim distanta geometrica * 1.25 (aproximare drumuri)
    if distanta_km is None:
        distanta_km = distanta_haversine_km(p1, p2) * 1.25

    CACHE_DISTANTE[cheie] = distanta_km
    return distanta_km


def obtine_drum_pe_strazi(traseu):
    """Extrage coordonatele exacte ale strazilor pentru a desena traseul pe harta."""
    drum_complet = []
    for i in range(len(traseu) - 1):
        p1, p2 = traseu[i], traseu[i + 1]
        try:
            url = (f"http://router.project-osrm.org/route/v1/driving/"
                   f"{p1[1]},{p1[0]};{p2[1]},{p2[0]}?overview=full&geometries=geojson")
            date = requests.get(url, timeout=3).json()
            if date.get("code") == "Ok":
                for c in date["routes"][0]["geometry"]["coordinates"]:
                    drum_complet.append((c[1], c[0]))  # (lat, lon)
            else:
                drum_complet.append((p1[0], p1[1]))
                drum_complet.append((p2[0], p2[1]))
        except Exception:
            drum_complet.append((p1[0], p1[1]))
            drum_complet.append((p2[0], p2[1]))
    return drum_complet

"""Services cartographiques gratuits de l'IGN (Géoplateforme) : géocodage, photo aérienne, plan IGN, cadastre.

Aucune clé n'est nécessaire. Toutes les fonctions lèvent ErreurReseau avec un message en français.
"""
from __future__ import annotations

import json
import math
import urllib.error
import urllib.parse
import urllib.request
from typing import List, Optional, Tuple

UA = "PhytoQuant/3 (logiciel de bureau)"
R_TERRE = 6378137.0


class ErreurReseau(Exception):
    pass


def _get(url: str, timeout: float = 20) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as rep:
            return rep.read()
    except urllib.error.HTTPError as e:
        raise ErreurReseau(f"Le service a répondu par une erreur {e.code}.") from e
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ErreurReseau("Service injoignable : vérifiez la connexion Internet.") from e


# ----------------------------------------------------------------------------- géocodage
def geocoder(adresse: str, limite: int = 5) -> List[Tuple[str, float, float]]:
    """Renvoie [(libellé, latitude, longitude)] depuis la Base Adresse Nationale."""
    q = urllib.parse.quote(adresse.strip())
    if not q:
        return []
    for base in ("https://data.geopf.fr/geocodage/search", "https://api-adresse.data.gouv.fr/search/"):
        try:
            d = json.loads(_get(f"{base}?q={q}&limit={limite}"))
            out = []
            for f in d.get("features", []):
                lon, lat = f["geometry"]["coordinates"][:2]
                out.append((f.get("properties", {}).get("label", adresse), float(lat), float(lon)))
            return out
        except (ErreurReseau, ValueError, KeyError):
            continue
    raise ErreurReseau("Adresse introuvable ou service de géocodage injoignable.")


# ----------------------------------------------------------------------------- projections locales
def vers_local(lat: float, lon: float, lat0: float, lon0: float) -> Tuple[float, float]:
    """Coordonnées en mètres autour d'un point d'origine (x vers l'est, y vers le sud, comme le plan)."""
    x = math.radians(lon - lon0) * R_TERRE * math.cos(math.radians(lat0))
    y = -math.radians(lat - lat0) * R_TERRE
    return x, y


def depuis_local(x: float, y: float, lat0: float, lon0: float) -> Tuple[float, float]:
    lat = lat0 - math.degrees(y / R_TERRE)
    lon = lon0 + math.degrees(x / (R_TERRE * math.cos(math.radians(lat0))))
    return lat, lon


def _merc(lat, lon):
    x = math.radians(lon) * R_TERRE
    y = math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)) * R_TERRE
    return x, y


# ----------------------------------------------------------------------------- images WMS
COUCHES = {
    "ortho": ("ORTHOIMAGERY.ORTHOPHOTOS", "image/jpeg"),
    "plan": ("GEOGRAPHICALGRIDSYSTEMS.PLANIGNV2", "image/png"),
    "cadastre": ("CADASTRALPARCELS.PARCELLAIRE_EXPRESS", "image/png"),
}


def image_wms(couche: str, lat: float, lon: float, largeur_m: float, hauteur_m: float, px_par_m: float = 8.0) -> bytes:
    """Image centrée sur (lat, lon), de largeur_m × hauteur_m mètres réels."""
    nom, fmt = COUCHES[couche]
    k = 1 / math.cos(math.radians(lat))          # facteur d'échelle de la projection Web Mercator
    cx, cy = _merc(lat, lon)
    bx, by = largeur_m / 2 * k, hauteur_m / 2 * k
    w = max(64, min(4096, int(largeur_m * px_par_m)))
    h = max(64, min(4096, int(hauteur_m * px_par_m)))
    params = {"SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap", "LAYERS": nom, "STYLES": "",
              "CRS": "EPSG:3857", "BBOX": f"{cx - bx},{cy - by},{cx + bx},{cy + by}", "WIDTH": w, "HEIGHT": h,
              "FORMAT": fmt, "TRANSPARENT": "TRUE" if fmt == "image/png" else "FALSE"}
    data = _get("https://data.geopf.fr/wms-r/wms?" + urllib.parse.urlencode(params), timeout=40)
    if data[:5] in (b"<?xml", b"<Serv") or b"ServiceException" in data[:400]:
        raise ErreurReseau("Le service IGN n'a pas renvoyé d'image pour cette zone.")
    return data


def image_emprise(couche: str, lat_min, lon_min, lat_max, lon_max, largeur_px: int = 1600) -> Tuple[bytes, int, int]:
    nom, fmt = COUCHES[couche]
    x1, y1 = _merc(lat_min, lon_min)
    x2, y2 = _merc(lat_max, lon_max)
    w = largeur_px
    h = max(64, int(w * (y2 - y1) / max(1e-6, (x2 - x1))))
    params = {"SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap", "LAYERS": nom, "STYLES": "",
              "CRS": "EPSG:3857", "BBOX": f"{x1},{y1},{x2},{y2}", "WIDTH": w, "HEIGHT": min(h, 4096),
              "FORMAT": fmt}
    return _get("https://data.geopf.fr/wms-r/wms?" + urllib.parse.urlencode(params), timeout=40), w, min(h, 4096)


# ----------------------------------------------------------------------------- cadastre
def _dans_polygone(lat, lon, anneau) -> bool:
    dedans = False
    n = len(anneau)
    for i in range(n):
        y1, x1 = anneau[i]
        y2, x2 = anneau[(i + 1) % n]
        if (y1 > lat) != (y2 > lat):
            x = x1 + (lat - y1) * (x2 - x1) / (y2 - y1)
            if lon < x:
                dedans = not dedans
    return dedans


def _anneaux(geom: dict, lat_ref: float) -> List[List[Tuple[float, float]]]:
    """Anneaux extérieurs en (lat, lon), en détectant l'ordre des axes."""
    t = geom.get("type")
    polys = geom["coordinates"] if t == "MultiPolygon" else [geom["coordinates"]] if t == "Polygon" else []
    out = []
    for poly in polys:
        if not poly:
            continue
        ring = poly[0]
        a, b = ring[0][0], ring[0][1]
        latlon = abs(a - lat_ref) < abs(b - lat_ref)
        out.append([(p[0], p[1]) if latlon else (p[1], p[0]) for p in ring])
    return out


def parcelle(lat: float, lon: float) -> Tuple[List[List[Tuple[float, float]]], dict]:
    """Parcelle cadastrale contenant le point : (anneaux en lat/lon, propriétés)."""
    geom = urllib.parse.quote(json.dumps({"type": "Point", "coordinates": [lon, lat]}))
    try:
        d = json.loads(_get(f"https://apicarto.ign.fr/api/cadastre/parcelle?geom={geom}"))
        for f in d.get("features", []):
            return _anneaux(f["geometry"], lat), f.get("properties", {})
    except (ErreurReseau, ValueError, KeyError):
        pass
    e = 0.0005
    params = {"SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature",
              "TYPENAMES": "CADASTRALPARCELS.PARCELLAIRE_EXPRESS:parcelle", "OUTPUTFORMAT": "application/json",
              "SRSNAME": "EPSG:4326", "BBOX": f"{lat - e},{lon - e},{lat + e},{lon + e},urn:ogc:def:crs:EPSG::4326", "COUNT": 50}
    d = json.loads(_get("https://data.geopf.fr/wfs/ows?" + urllib.parse.urlencode(params), timeout=30))
    for f in d.get("features", []):
        anneaux = _anneaux(f["geometry"], lat)
        if any(_dans_polygone(lat, lon, a) for a in anneaux):
            return anneaux, f.get("properties", {})
    raise ErreurReseau("Aucune parcelle cadastrale trouvée à cet endroit.")


# ----------------------------------------------------------------------------- itinéraires
def lien_itineraire(points: List[Tuple[float, float]]) -> str:
    return "https://www.google.com/maps/dir/" + "/".join(f"{la:.6f},{lo:.6f}" for la, lo in points)

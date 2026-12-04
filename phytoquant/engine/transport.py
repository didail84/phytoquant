"""Fournisseurs, offres de prix, prix lissés et transport des granulats."""
from __future__ import annotations

import datetime as dt
import math
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

CODES_VRAC = ("G_", "GAB_PIERRE")      # articles livrés en vrac par camion


def est_vrac(code: str) -> bool:
    return any(code.startswith(p) for p in CODES_VRAC)


def distance_km(lat1, lon1, lat2, lon2) -> float:
    """Distance à vol d'oiseau (km)."""
    if not (lat1 and lon1 and lat2 and lon2):
        return math.nan
    R = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


def _date(s) -> Optional[dt.date]:
    try:
        return dt.date.fromisoformat(str(s)[:10])
    except ValueError:
        return None


def prix_lisse(article: dict, reg_prix: dict, date_travaux: Optional[dt.date] = None) -> Tuple[float, str]:
    """Prix moyen des derniers mois, projeté à la date des travaux avec la hausse annuelle prévue."""
    base = float(article.get("prix_achat") or 0)
    hist = [(d, float(h.get("prix") or 0)) for h in article.get("historique", []) if (d := _date(h.get("date")))]
    auj = dt.date.today()
    mois = int(reg_prix.get("mois_lissage", 12) or 12)
    recents = [p for d, p in hist if (auj - d).days <= mois * 30.5 and p > 0]
    if recents:
        base = (sum(recents) + base) / (len(recents) + 1)
    hausse = float(reg_prix.get("hausse_annuelle", 0) or 0) / 100
    cible = date_travaux or auj
    jours = max(0, (cible - auj).days)
    p = base * (1 + hausse) ** (jours / 365.25)
    txt = f"lissé sur {len(recents) + 1} prix" + (f", +{hausse * 100:.1f} %/an jusqu'au {cible.strftime('%d/%m/%Y')}" if jours else "")
    return p, txt


@dataclass
class Approvisionnement:
    code: str
    fournisseur: str
    prix: float
    distance_km: float
    note: str


def coordonnees_fournisseurs(fournisseurs: List[dict]) -> Dict[str, Tuple[float, float, bool]]:
    return {f["nom"]: (float(f.get("lat") or 0), float(f.get("lon") or 0), bool(f.get("transport_inclus")))
            for f in fournisseurs}


def distance_route(fourn: str, coords, lat, lon, reg_t: dict) -> float:
    c = coords.get(fourn)
    d = math.nan
    if c and c[0] and lat:
        d = distance_km(c[0], c[1], lat, lon) * float(reg_t.get("facteur_route", 1.3))
    if not math.isfinite(d):
        d = float(reg_t.get("distance_defaut_km", 25))
    return d


def cout_transport(tonnes: float, km: float, reg_t: dict) -> Tuple[int, float]:
    cap = max(1.0, float(reg_t.get("capacite_t", 19)))
    rot = math.ceil(tonnes / cap - 1e-9) if tonnes > 0 else 0
    cout = rot * (2 * km * float(reg_t.get("cout_km", 2.2)) + float(reg_t.get("forfait_rotation", 45)))
    return rot, cout


def choisir(code: str, article: dict, tonnes: float, offres: List[dict], fournisseurs: List[dict],
            lat: float, lon: float, reg_t: dict, prix_base: float) -> Approvisionnement:
    """Choisit le fournisseur le moins cher rendu chantier (prix + part de transport) pour un article en vrac."""
    coords = coordonnees_fournisseurs(fournisseurs)
    candidats = [(article.get("fournisseur", ""), prix_base, "bibliothèque")]
    for o in offres:
        if o.get("code") == code and float(o.get("prix") or 0) > 0:
            candidats.append((o.get("fournisseur", ""), float(o["prix"]), f"offre du {o.get('date', '')}"))
    best = None
    for fourn, prix, src in candidats:
        km = distance_route(fourn, coords, lat, lon, reg_t)
        inclus = coords.get(fourn, (0, 0, False))[2]
        _, ct = cout_transport(tonnes, km, reg_t) if not inclus else (0, 0.0)
        total = prix * tonnes + ct
        if best is None or total < best[0] - 1e-9:
            best = (total, Approvisionnement(code, fourn, prix, km, src))
        if not reg_t.get("choisir_moins_cher", True):
            break
    return best[1]

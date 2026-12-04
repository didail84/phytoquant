"""Étude de sol : test de perméabilité Porchet et choix des filières possibles."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from .calcul import fr


@dataclass
class ResultatPorchet:
    valeurs: List[Tuple[str, float]]          # (nom du trou, K en mm/h)
    k_moyen: Optional[float]
    k_min: Optional[float]
    perm: Optional[str]                        # clé PERMEABILITES à appliquer
    classe: str
    recommandations: List[str] = field(default_factory=list)
    filieres_conseillees: List[str] = field(default_factory=list)
    alertes: List[str] = field(default_factory=list)


def surface_mouillee(forme: str, dim_m: float, h_m: float) -> float:
    """Surface mouillée du trou (fond + parois) en m²."""
    if forme == "carre":
        return dim_m ** 2 + 4 * dim_m * h_m
    r = dim_m / 2
    return math.pi * r ** 2 + 2 * math.pi * r * h_m


def k_niveau_constant(volume_l: float, duree_min: float, forme: str, dim_mm: float, h_cm: float) -> float:
    """Porchet à niveau constant : K (mm/h) = volume ajouté (L) / (surface mouillée (m²) × durée (h))."""
    sm = surface_mouillee(forme, dim_mm / 1000, h_cm / 100)
    t = duree_min / 60
    if sm <= 0 or t <= 0:
        return math.nan
    return volume_l / (sm * t)


def k_niveau_variable(h1_cm: float, h2_cm: float, duree_min: float, dim_mm: float) -> float:
    """Porchet à niveau variable (trou rond) : K = r / (2 Δt) × ln((h1 + r/2) / (h2 + r/2)), converti en mm/h."""
    r = dim_mm / 2000
    h1, h2 = h1_cm / 100, h2_cm / 100
    t = duree_min * 60
    if t <= 0 or h2 <= 0 or h1 <= h2:
        return math.nan
    k = r / (2 * t) * math.log((h1 + r / 2) / (h2 + r / 2))
    return k * 3.6e6


def analyser(d: dict) -> ResultatPorchet:
    """d = {"methode": "constant"|"variable", "forme": "rond"|"carre", "dim_mm", "h_cm",
            "essais": [{"nom", "volume_l", "duree_min"} | {"nom", "h1_cm", "h2_cm", "duree_min"}],
            "nappe_cm", "rocher_cm", "hydromorphie_cm", "pente_pct"}"""
    meth = d.get("methode", "constant")
    forme = d.get("forme", "rond")
    dim = float(d.get("dim_mm", 150) or 150)
    h = float(d.get("h_cm", 15) or 15)
    vals = []
    for i, e in enumerate(d.get("essais", [])):
        try:
            if meth == "variable":
                k = k_niveau_variable(float(e.get("h1_cm") or 0), float(e.get("h2_cm") or 0), float(e.get("duree_min") or 0), dim)
            else:
                k = k_niveau_constant(float(e.get("volume_l") or 0), float(e.get("duree_min") or 0), forme, dim, h)
        except (TypeError, ValueError):
            k = math.nan
        if math.isfinite(k) and k > 0:
            vals.append((e.get("nom") or f"Trou {i + 1}", k))
    if not vals:
        return ResultatPorchet([], None, None, None, "Aucune mesure exploitable",
                               ["Saisissez au moins un essai complet (3 trous conseillés)."])
    km = sum(k for _, k in vals) / len(vals)
    kmin = min(k for _, k in vals)
    rec, fil, al = [], [], []
    if len(vals) < 3:
        al.append("Moins de 3 trous : la mesure est peu représentative (3 trous minimum conseillés sur la zone de traitement).")
    if max(k for _, k in vals) > 3 * kmin:
        al.append("Les trous donnent des résultats très différents : sol hétérogène, à vérifier par sondages.")
    if km < 15:
        perm, classe = "bad", "Sol peu perméable (< 15 mm/h)"
        rec.append("Infiltration par épandage impossible : filière étanche ou drainée avec rejet vers un exutoire.")
        fil += ["aq_fvfh", "phyto", "fte_fsd", "microstation"]
    elif km < 30:
        perm, classe = "lo_max", "Sol moyennement perméable (15 à 30 mm/h)"
        rec.append("Épandage possible avec la longueur haute du DTU 64.1, ou filière agréée suivie d'une infiltration.")
        fil += ["fte_epandage", "aq_fvfh", "aq_fv", "phyto", "microstation", "fte_fsnd"]
    elif km <= 500:
        perm, classe = "hi", "Sol perméable (30 à 500 mm/h)"
        rec.append("Épandage en sol naturel possible (DTU 64.1), ou toute filière agréée avec infiltration.")
        fil += ["fte_epandage", "aq_fv", "aq_fvfh", "phyto", "microstation", "fte_fsnd"]
    else:
        perm, classe = "bad", "Sol très perméable (> 500 mm/h)"
        rec.append("Le sol épure mal : filtre à sable non drainé (sol reconstitué) ou filière agréée avec infiltration contrôlée.")
        fil += ["fte_fsnd", "aq_fvfh", "phyto", "fte_tertre"]
    nappe = float(d.get("nappe_cm") or 0)
    roche = float(d.get("rocher_cm") or 0)
    hydro = float(d.get("hydromorphie_cm") or 0)
    pente = float(d.get("pente_pct") or 0)
    if 0 < nappe < 100 or 0 < hydro < 100:
        rec.append(f"Nappe ou traces d'hydromorphie à faible profondeur ({fr(min(x for x in (nappe, hydro) if x > 0), 0)} cm) : "
                   "pas d'infiltration en fond de fouille ; filière étanche (filtre planté, filtre drainé) ou tertre.")
        fil = [f for f in fil if f not in ("fte_epandage", "fte_fsnd")] + ["fte_tertre"]
    if 0 < roche < 120:
        rec.append(f"Roche à {fr(roche, 0)} cm : terrassement limité ; tertre ou filière hors sol (gabions) à privilégier.")
        fil = [f for f in fil if f != "fte_epandage"] + ["fte_tertre"]
    if pente > 10:
        rec.append(f"Pente de {fr(pente, 0)} % : épandage déconseillé au-delà de 10 % ; prévoir des terrasses ou une filière compacte.")
        fil = [f for f in fil if f != "fte_epandage"]
    vus = []
    for f in fil:
        if f not in vus:
            vus.append(f)
    return ResultatPorchet(vals, km, kmin, perm, classe, rec, vus, al)

"""Chiffrage : prix fournisseurs, conditionnements, main-d'œuvre, locations, marges, planning, comparatif."""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .calcul import Resultat, Parametres, FILIERES, calculer, ORDRE_LOTS, fr
from . import transport as T

LOT_OUVRAGES = "Ouvrages complémentaires"


@dataclass
class LigneChiffrage:
    lot: str
    code: str
    designation: str
    specification: str
    unite: str
    quantite: float
    q_commande: float
    conditionnement: str
    fournisseur: str
    prix_achat: float
    fournitures: float
    heures: float
    main_oeuvre: float
    materiel: float
    manquant: bool = False
    groupe: Optional[Tuple] = None          # (index, désignation, unité, quantité) pour un ouvrage composé
    note: str = ""

    @property
    def debourse(self) -> float:
        return self.fournitures + self.main_oeuvre + self.materiel


@dataclass
class Location:
    nom: str
    jours: float
    prix_jour: float

    @property
    def total(self) -> float:
        return self.jours * self.prix_jour


@dataclass
class Phase:
    lot: str
    heures: float
    jours: float
    debut: float
    fin: float


@dataclass
class Chiffrage:
    lignes: List[LigneChiffrage]
    locations: List[Location]
    planning: List[Phase]
    taux_horaire: float
    effectif: int
    fournitures: float = 0.0
    main_oeuvre: float = 0.0
    materiel: float = 0.0
    total_locations: float = 0.0
    debourse_sec: float = 0.0
    frais_generaux: float = 0.0
    marge: float = 0.0
    prix_vente_ht: float = 0.0
    tva_taux: float = 10.0
    tva: float = 0.0
    ttc: float = 0.0
    coefficient: float = 1.0
    heures: float = 0.0
    jours: float = 0.0
    manquants: List[str] = field(default_factory=list)

    def par_fournisseur(self) -> Dict[str, List[LigneChiffrage]]:
        """Lignes regroupées par fournisseur et par article (pour les bons de commande)."""
        out: Dict[str, Dict[str, LigneChiffrage]] = {}
        for l in self.lignes:
            if l.fournitures <= 0 and l.prix_achat <= 0:
                continue
            f = out.setdefault(l.fournisseur or "Sans fournisseur", {})
            if l.code in f:
                a = f[l.code]
                a.quantite += l.quantite
                a.q_commande += l.q_commande
                a.fournitures += l.fournitures
            else:
                f[l.code] = copy.copy(l)
        return {k: list(v.values()) for k, v in sorted(out.items())}

    def lignes_devis(self) -> List[Tuple[str, List[Tuple[str, str, float, str, float, float]]]]:
        """(lot, [(désignation, spécification, quantité, unité, PU vente HT, total HT)])."""
        k = self.coefficient
        lots: Dict[str, list] = {}
        if self.total_locations > 0:
            lots["Installation de chantier"] = [("Amenée, repli, matériel et installation de chantier",
                                                 f"{fr(self.jours, 1)} jour(s) de chantier", 1.0, "ens.",
                                                 self.total_locations * k, self.total_locations * k)]
        groupes: Dict[Tuple, float] = {}
        for l in self.lignes:
            tot = l.debourse * k
            if tot <= 0:
                continue
            if l.groupe:
                groupes[(l.lot,) + tuple(l.groupe)] = groupes.get((l.lot,) + tuple(l.groupe), 0.0) + tot
                continue
            pu = tot / l.quantite if l.quantite else tot
            lots.setdefault(l.lot, []).append((l.designation, l.specification, l.quantite, l.unite, pu, tot))
        for (lot, _i, des, u, q), tot in groupes.items():
            lots.setdefault(lot, []).append((des, "ouvrage composé (fournitures et pose)", q, u, tot / q if q else tot, tot))
        ordre = ["Installation de chantier"] + ORDRE_LOTS
        return [(lot, lots[lot]) for lot in ordre if lot in lots] + [(lot, v) for lot, v in lots.items() if lot not in ordre]


def _cond_txt(a: dict) -> str:
    c = float(a.get("conditionnement") or 0)
    if c <= 0:
        return a.get("libelle_cond", "") or ""
    lib = a.get("libelle_cond") or ""
    return lib if lib else f"par {fr(c, 0)} {a.get('unite', '')}"


@dataclass
class Besoin:
    lot: str
    code: str
    designation: str
    specification: str
    unite: str
    quantite: float
    q_commande: Optional[float] = None
    groupe: Optional[Tuple] = None


def besoins_projet(r: Resultat, ouvrages: Optional[List[dict]], lib: Dict[str, dict]) -> Tuple[List[Besoin], List[Tuple]]:
    """Lignes à chiffrer : quantitatif + ouvrages composés ajoutés au projet. Renvoie aussi la MO propre des ouvrages."""
    out = [Besoin(lot, l.code, l.designation, l.specification, l.unite, l.quantite, l.q_commande)
           for lot, l in r.toutes_lignes() if l.code and l.quantite > 0]
    mo_ouvrages = []
    defs = {o["code"]: o for o in (ouvrages or [])}
    for i, oa in enumerate(r.p.ouvrages_ajoutes or []):
        o = defs.get(oa.get("code"))
        q = float(oa.get("quantite") or 0)
        if not o or q <= 0:
            continue
        lot = o.get("lot") or LOT_OUVRAGES
        g = (i, o["designation"], o.get("unite", "u"), q)
        for c in o.get("composants", []):
            a = lib.get(c["code"], {})
            out.append(Besoin(lot, c["code"], a.get("designation", c["code"]), f"pour : {o['designation']}",
                              a.get("unite", ""), q * float(c.get("quantite") or 0), None, g))
        if float(o.get("temps_mo") or 0) > 0:
            mo_ouvrages.append((lot, g, q * float(o["temps_mo"])))
    return out, mo_ouvrages


def chiffrer(r: Resultat, articles: List[dict], reglages: dict, ouvrages: Optional[List[dict]] = None,
             fournisseurs: Optional[dict] = None) -> Chiffrage:
    C = reglages.get("chiffrage", {})
    th = float(C.get("taux_horaire", 45))
    eff = max(1, int(C.get("effectif", 3)))
    hj = float(C.get("heures_jour", 7))
    lib = {a["code"]: a for a in articles}
    RT = reglages.get("transport", {})
    RP = reglages.get("prix", {})
    try:
        date_tx = T.dt.date.fromisoformat(r.p.date_travaux) if r.p.date_travaux else None
    except ValueError:
        date_tx = None
    besoins_l, mo_ouvrages = besoins_projet(r, ouvrages, lib)

    # quantités par article pour arrondir aux conditionnements une seule fois
    besoins: Dict[str, float] = {}
    forces: Dict[str, float] = {}
    for b in besoins_l:
        besoins[b.code] = besoins.get(b.code, 0.0) + b.quantite
        forces[b.code] = forces.get(b.code, 0.0) + (b.q_commande if b.q_commande is not None else b.quantite)
    ratio: Dict[str, float] = {}
    for code, q in besoins.items():
        a = lib.get(code)
        qc = forces[code]
        if a:
            cond = float(a.get("conditionnement") or 0)
            if cond > 0:
                qc = math.ceil(qc / cond - 1e-9) * cond
        ratio[code] = (qc / q) if q > 0 else 1.0

    # prix unitaire retenu et fournisseur (prix lissés, vrac rendu chantier)
    prix_u: Dict[str, Tuple[float, str, str]] = {}
    tonnes_fourn: Dict[str, float] = {}
    dist_fourn: Dict[str, float] = {}
    fdata = fournisseurs or {"fournisseurs": [], "offres": []}
    for code, q in besoins.items():
        a = lib.get(code)
        if not a:
            continue
        pa = float(a.get("prix_achat") or 0)
        note = ""
        if RP.get("utiliser_lisses"):
            pa, note = T.prix_lisse(a, RP, date_tx)
        fourn = a.get("fournisseur", "")
        if T.est_vrac(code) and a.get("unite") == "t" and fournisseurs is not None:
            t_cmd = q * ratio.get(code, 1.0)
            ap = T.choisir(code, a, t_cmd, fdata["offres"], fdata["fournisseurs"], r.p.lat, r.p.lon, RT, pa)
            fourn, pa = ap.fournisseur, ap.prix
            note = (note + " · " if note else "") + f"{ap.note}, {fr(ap.distance_km, 0)} km"
            coords = T.coordonnees_fournisseurs(fdata["fournisseurs"])
            if not coords.get(fourn, (0, 0, False))[2]:
                tonnes_fourn[fourn] = tonnes_fourn.get(fourn, 0.0) + t_cmd
                dist_fourn[fourn] = ap.distance_km
        prix_u[code] = (pa, fourn, note)

    lignes: List[LigneChiffrage] = []
    manquants = set()
    for b in besoins_l:
        a = lib.get(b.code)
        if not a:
            manquants.add(b.code)
            lignes.append(LigneChiffrage(b.lot, b.code, b.designation, b.specification, b.unite, b.quantite, b.quantite,
                                         "", "", 0, 0, 0, 0, 0, True, b.groupe))
            continue
        qc = b.quantite * ratio.get(b.code, 1.0)
        pa, fourn, note = prix_u[b.code]
        h = b.quantite * float(a.get("temps_mo") or 0)
        lignes.append(LigneChiffrage(
            b.lot, b.code, b.designation, b.specification, b.unite, b.quantite, qc, _cond_txt(a),
            fourn, pa, qc * pa, h, h * th, b.quantite * float(a.get("materiel") or 0), False, b.groupe, note))
    for lot, g, h in mo_ouvrages:
        lignes.append(LigneChiffrage(lot, "MO_OUVRAGE", f"Main-d'œuvre : {g[1]}", "", "h", h, h, "", "", 0, 0, h, h * th, 0,
                                     False, g))
    # transport des granulats en vrac
    for fourn, t in sorted(tonnes_fourn.items()):
        km = dist_fourn.get(fourn, float(RT.get("distance_defaut_km", 25)))
        rot, cout = T.cout_transport(t, km, RT)
        if rot:
            lignes.append(LigneChiffrage("Granulats", "TRANSPORT", f"Transport des granulats — {fourn}",
                                         f"{fr(t, 1)} t · {rot} rotation(s) de {fr(float(RT.get('capacite_t', 19)), 0)} t · {fr(km, 0)} km",
                                         "rotation", rot, rot, "", "Transporteur", cout / rot, cout, 0, 0, 0))

    # planning : lots enchaînés
    heures_lot: Dict[str, float] = {}
    for l in lignes:
        heures_lot[l.lot] = heures_lot.get(l.lot, 0.0) + l.heures
    planning: List[Phase] = []
    t = 0.0
    for lot in ORDRE_LOTS + [x for x in heures_lot if x not in ORDRE_LOTS]:
        h = heures_lot.get(lot, 0.0)
        if h <= 0:
            continue
        j = max(0.5, math.ceil(h / (eff * hj) * 2) / 2)
        planning.append(Phase(lot, h, j, t, t + j))
        t += j
    jours = t

    locs: List[Location] = []
    for e in reglages.get("engins", []):
        lots = e.get("lots", [])
        if "*" in lots:
            j = jours
        else:
            j = sum(ph.jours for ph in planning if ph.lot in lots)
        if j > 0:
            locs.append(Location(e["nom"], j, float(e.get("prix_jour", 0))))

    ch = Chiffrage(lignes, locs, planning, th, eff)
    ch.fournitures = sum(l.fournitures for l in lignes)
    ch.main_oeuvre = sum(l.main_oeuvre for l in lignes)
    ch.materiel = sum(l.materiel for l in lignes)
    ch.total_locations = sum(x.total for x in locs)
    ch.heures = sum(l.heures for l in lignes)
    ch.jours = jours
    ch.debourse_sec = ch.fournitures + ch.main_oeuvre + ch.materiel + ch.total_locations
    ch.frais_generaux = ch.debourse_sec * float(C.get("frais_generaux", 15)) / 100
    base = ch.debourse_sec + ch.frais_generaux
    ch.marge = base * float(C.get("marge", 12)) / 100
    ch.prix_vente_ht = base + ch.marge
    ch.tva_taux = float(r.p.tva)
    ch.tva = ch.prix_vente_ht * ch.tva_taux / 100
    ch.ttc = ch.prix_vente_ht + ch.tva
    ch.coefficient = ch.prix_vente_ht / ch.debourse_sec if ch.debourse_sec > 0 else 1.0
    ch.manquants = sorted(manquants)
    return ch


@dataclass
class LigneComparatif:
    cle: str
    nom: str
    modele: int
    surface_traitement: float
    emprise: float
    granulats_t: float
    deblais_m3: float
    postes: int
    prix_ht: float
    erreurs: int
    jours: float


def comparer(p: Parametres, articles: List[dict], reglages: dict, fournisseurs: Optional[dict] = None) -> List[LigneComparatif]:
    out = []
    collectif = int(p.eh) > 20
    for cle, F in FILIERES.items():
        fam = F.get("famille")
        if collectif != (fam == "collectif"):
            continue
        if fam != "collectif" and int(p.eh) > max(F["modeles"]):
            continue
        q = Parametres.from_dict({**p.to_dict(), "filiere": cle, "dist_plan": False, "plan": {}, "ouvrages_ajoutes": []})
        try:
            r = calculer(q, reglages)
            c = chiffrer(r, articles, reglages, None, fournisseurs)
        except Exception:
            continue
        out.append(LigneComparatif(cle, F["nom"], r.modele, r.surface_traitement, r.emprise, r.granulats_t,
                                   r.deblais_m3, r.postes, c.prix_vente_ht,
                                   sum(1 for n, _ in r.alertes if n == "erreur"), c.jours))
    return sorted(out, key=lambda x: (x.erreurs > 0, x.prix_ht))

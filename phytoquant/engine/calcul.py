"""Moteur de calcul PhytoQuant 2 — métré d'une filière d'assainissement.

Familles : filtres plantés agréés (Aquatiris, Phytostation), fosse toutes eaux + épandage,
filtres à sable drainé / non drainé, tertre, micro-station, collectif FPR 2 étages.
Unités : mètres, m², m³, tonnes. Cotes altimétriques en mètres (NGF ou relatives).
"""
from __future__ import annotations

import json
import math
import sys
from dataclasses import dataclass, field, asdict, fields
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from . import geometrie as geo


# ----------------------------------------------------------------------------- données
def _dossier_donnees() -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base / "data" if (base / "data").exists() else base / "phytoquant" / "data"


def charger_filieres() -> dict:
    with open(_dossier_donnees() / "filieres.json", encoding="utf-8") as f:
        d = json.load(f)
    return d


_BRUT = charger_filieres()
COUCHES_DTU = _BRUT.get("_couches_dtu", {})
FILIERES_STANDARD = {k: v for k, v in _BRUT.items() if not k.startswith("_")}
FILIERES: dict = {}


def recharger_filieres() -> None:
    """Fusionne les filières livrées et vos filières personnalisées (même objet, mis à jour sur place)."""
    from .reglages import charger_filieres_perso
    FILIERES.clear()
    FILIERES.update(FILIERES_STANDARD)
    for k, v in charger_filieres_perso().items():
        v = dict(v)
        v["perso"] = True
        FILIERES[k] = v


recharger_filieres()

PERMEABILITES = {
    "lo_max": ("15 à 30 mm/h — longueur haute (prudent)", 90.0, 30.0),
    "lo_min": ("15 à 30 mm/h — longueur basse", 60.0, 20.0),
    "hi": ("30 à 500 mm/h", 45.0, 15.0),
    "bad": ("< 15 ou > 500 mm/h (épandage inadapté)", math.nan, math.nan),
}
EXUTOIRES = {"infiltration": "Infiltration — tranchées DTU 64.1", "milieu": "Rejet au milieu superficiel / réseau"}

AGREMENT, DTU, CALCUL, CONFIRMER, INFO = "agrement", "dtu", "calcul", "confirmer", "info"
LIBELLE_ORIGINE = {AGREMENT: "Agrément", DTU: "DTU 64.1", CALCUL: "Calcul", CONFIRMER: "À confirmer", INFO: "Info"}

ORDRE_LOTS = ["Terrassement", "Prétraitement", "Relevage", "Gabions", "Étanchéité", "Réseaux", "Granulats",
              "Traitement", "Regards et équipements", "Épandage", "Plantation", "Vérifications"]

REGLES_DEFAUT = [
    {"de": "infiltration", "a": "habitation", "min": 5.0, "texte": "Zone d'infiltration à 5 m minimum de l'habitation (DTU 64.1)"},
    {"de": "infiltration", "a": "limite", "min": 3.0, "texte": "Zone d'infiltration à 3 m minimum des limites de propriété"},
    {"de": "infiltration", "a": "arbre", "min": 3.0, "texte": "Zone d'infiltration à 3 m minimum des arbres et plantations"},
    {"de": "tout", "a": "captage", "min": 35.0, "texte": "Tout dispositif à 35 m minimum d'un captage d'eau potable"},
]


# ----------------------------------------------------------------------------- paramètres
@dataclass
class Parametres:
    client: str = ""
    commune: str = ""
    reference: str = ""
    adresse: str = ""
    filiere: str = "aq_fvfh"
    eh: int = 5
    exutoire: str = "infiltration"
    # plan
    d1: float = 8.0
    d2: float = 1.5
    d3: float = 4.0
    dist_plan: bool = False
    w_fv: float = 0.0
    w_fh: float = 0.0
    # gabions
    g_h: float = 1.0
    g_t: float = 0.3
    g_l: float = 1.0
    g_remplir: bool = True
    g_dens: float = 1.5
    p_fv: float = 0.4
    p_fh: float = 0.8
    surl: float = 0.3
    # étanchéité, réseaux
    rabat: float = 0.3
    geo_n: int = 2
    dr_sp: float = 1.5
    barre: float = 4.0
    chute: float = 10.0
    pl_dens: float = 6.0
    pouz: float = 1.0
    tr_largeur: float = 0.40
    tr_prof: float = 0.60
    lit_pose: float = 0.10
    # prétraitement / filières DTU
    prof_fte: float = 0.50
    ventil_l: float = 8.0
    perm_tertre: str = "permeable"
    # collectif
    debit_eh: float = 150.0
    dco_eh: float = 120.0
    # épandage
    perm: str = "hi"
    pp: int = 0
    l_ligne: float = 15.0
    e_w: float = 0.5
    e_d: float = 0.7
    g_sous: float = 0.2
    g_sur: float = 0.1
    entr: float = 1.5
    foi: float = 1.25
    # altimétrie
    alti: bool = False
    z_maison: float = 100.0
    prof_sortie: float = 0.40
    z_u1: float = 100.0
    z_u2: float = 100.0
    z_ex: float = 100.0
    z_rejet: float = 99.0
    pente_collecte: float = 2.0
    pente_liaison: float = 1.0
    pente_rejet: float = 1.0
    # chiffrage
    tva: float = 10.0
    date_travaux: str = ""
    lat: float = 0.0
    lon: float = 0.0
    # plan de positionnement (positions, fond de plan, obstacles)
    plan: dict = field(default_factory=dict)
    # ouvrages complémentaires ajoutés au devis : [{"code", "quantite"}]
    ouvrages_ajoutes: list = field(default_factory=list)
    # étude de sol (test de perméabilité Porchet)
    porchet: dict = field(default_factory=dict)
    # suivi du réalisé : {"heures": [...], "achats": [...]}
    realise: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Parametres":
        p = cls()
        for f in fields(cls):
            if f.name not in d or d[f.name] is None:
                continue
            v = d[f.name]
            try:
                t = f.type if isinstance(f.type, str) else f.type.__name__
                if t == "float":
                    v = float(v)
                elif t == "int":
                    v = int(v)
                elif t == "bool":
                    v = bool(v)
                elif t == "dict":
                    v = dict(v) if isinstance(v, dict) else {}
                elif t == "list":
                    v = list(v) if isinstance(v, list) else []
                else:
                    v = str(v)
                setattr(p, f.name, v)
            except (TypeError, ValueError):
                pass
        if p.filiere not in FILIERES:
            p.filiere = next(iter(FILIERES))
        if p.perm not in PERMEABILITES:
            p.perm = "hi"
        if p.exutoire not in EXUTOIRES:
            p.exutoire = "infiltration"
        return p


# ----------------------------------------------------------------------------- structures
@dataclass
class Couche:
    nom: str
    granulo: str
    ep: float
    dens: float
    ok: bool
    code: Optional[str] = None
    volume: float = 0.0

    @property
    def granulo_court(self) -> str:
        return self.granulo.split(" ·")[0]


@dataclass
class Bloc:
    """Filtre planté (un ou plusieurs lits côte à côte) ceinturé de gabions."""
    code: str
    nom: str
    surface: float
    lits: int
    s_lit: float
    w: float
    L: float
    inner_w: float
    out_w: float
    out_L: float
    h_substrat: float
    h_filtre: float
    gab_ml: float
    ex_w: float
    ex_L: float
    ex_v: float
    mem_w: float
    mem_L: float
    mem_a: float
    profondeur: float
    couches: List[Couche]
    bande_pouz: float = 0.0


@dataclass
class Epandage:
    pp: int
    l_tot: float
    n: int
    l: float
    ex_v: float
    gr_v: float
    tv_v: float
    geo: float
    distrib: float
    bouclage: float
    emp_w: float
    emp_L: float


@dataclass
class Unite:
    """Ouvrage posé sur le plan, avec ses cotes d'entrée / sortie relatives au terrain naturel."""
    code: str
    nom: str
    w: float                 # emprise hors tout, sens x (m)
    L: float                 # emprise hors tout, sens y (m)
    kind: str                # filtre | cuve | tranchees | massif | tertre
    infiltration: bool
    z_in: float
    z_out: Optional[float]
    surface: float = 0.0
    lits: int = 1
    w_lit: float = 0.0
    L_lit: float = 0.0
    t: float = 0.0
    bande: float = 0.0
    tranchees: Optional[Tuple[int, float, float, float]] = None
    sommet: Optional[Tuple[float, float]] = None
    exutoire: bool = False
    volume: float = 0.0


@dataclass
class Segment:
    de: str
    vers: str
    longueur: float
    pente: float
    z_depart: float
    z_arrivee: float
    tn_depart: float
    tn_arrivee: float
    gravitaire: bool = True
    marge: float = 0.0
    hmt: float = 0.0
    refoulement: bool = False


@dataclass
class Controle:
    texte: str
    objet: str
    mesure: float
    minimum: float

    @property
    def ok(self) -> bool:
        return self.mesure + 1e-9 >= self.minimum


@dataclass
class Ligne:
    designation: str
    specification: str
    quantite: float
    unite: str
    origine: str
    decimales: int = 2
    code: Optional[str] = None
    q_commande: Optional[float] = None
    note: str = ""


@dataclass
class Resultat:
    p: Parametres
    filiere: dict
    famille: str
    modele: int
    blocs: List[Bloc]
    unites: List[Unite]
    ep: Optional[Epandage]
    alertes: List[Tuple[str, str]]
    segments: List[Segment] = field(default_factory=list)
    controles: List[Controle] = field(default_factory=list)
    sections: List[Tuple[str, List[Ligne]]] = field(default_factory=list)
    panneaux_epdm: List[Tuple[str, float, float]] = field(default_factory=list)
    calepinage_epdm: List[str] = field(default_factory=list)
    calepinage_geo: List[str] = field(default_factory=list)
    surface_plantee: float = 0.0
    surface_traitement: float = 0.0
    emprise: float = 0.0
    gabions_ml: float = 0.0
    gabions_modules: int = 0
    granulats_t: float = 0.0
    deblais_m3: float = 0.0
    points_alim: int = 0
    postes: int = 0
    longueurs: Dict[str, float] = field(default_factory=dict)

    # compatibilité module 1
    @property
    def fv(self) -> Optional[Bloc]:
        return self.blocs[0] if self.blocs else None

    @property
    def fh(self) -> Optional[Bloc]:
        return self.blocs[1] if len(self.blocs) > 1 else None

    def toutes_lignes(self):
        for titre, ls in self.sections:
            for l in ls:
                yield titre, l


# ----------------------------------------------------------------------------- outils
def fr(x: float, d: int = 2) -> str:
    if x is None or not isinstance(x, (int, float)) or not math.isfinite(x):
        return "—"
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


def surface_modele(regle: dict, modele: int) -> float:
    if regle["type"] == "par_eh":
        return regle["valeur"] * modele
    return float(regle["valeurs"][str(modele)])


def _couches(defs) -> List[Couche]:
    return [Couche(c["nom"], c["granulo"], c["ep"], c["dens"], bool(c["ok"]), c.get("code")) for c in defs]


def bloc_filtre(code, nom, surface, lits, largeur, couches_def, revanche, profondeur, p: Parametres) -> Bloc:
    s_lit = surface / lits
    w = largeur if largeur and largeur > 0 else max(1.0, round(math.sqrt(s_lit), 1))
    L = s_lit / w
    t = p.g_t
    inner_w = lits * w + (lits - 1) * t
    out_w, out_L = inner_w + 2 * t, L + 2 * t
    couches = _couches(couches_def)
    for c in couches:
        c.volume = surface * c.ep
    h_sub = sum(c.ep for c in couches)
    gab_ml = 2 * ((inner_w + t) + (L + t)) + (lits - 1) * L
    ex_w, ex_L = out_w + 2 * p.surl, out_L + 2 * p.surl
    mem_w = w + 2 * p.g_h + 2 * p.rabat
    mem_L = L + 2 * p.g_h + 2 * p.rabat
    return Bloc(code, nom, surface, lits, s_lit, w, L, inner_w, out_w, out_L, h_sub, h_sub + revanche,
                gab_ml, ex_w, ex_L, ex_w * ex_L * profondeur, mem_w, mem_L, mem_w * mem_L * lits,
                profondeur, couches)


def calepiner(panneaux: List[Tuple[str, float, float]], rouleaux: List[float], recouvrement: float):
    """Choisit les lés pour chaque panneau. Renvoie (m² commandés, lignes de détail)."""
    rouleaux = sorted(r for r in rouleaux if r > 0) or [2.0]
    total, det = 0.0, []
    for nom, a, b in panneaux:
        best = None
        for larg, long in ((min(a, b), max(a, b)), (max(a, b), min(a, b))):
            fit = [r for r in rouleaux if r >= larg]
            if fit:
                r = fit[0]
                cand = (r * long, 1, r, long)
            else:
                r = rouleaux[-1]
                n = math.ceil((larg - recouvrement) / max(0.1, r - recouvrement))
                cand = (n * r * long, n, r, long)
            if best is None or cand[0] < best[0] - 1e-9:
                best = cand
        m2, n, r, long = best
        total += m2
        det.append(f"{nom} : {n} lé{'s' if n > 1 else ''} de {fr(r)} m × {fr(long)} m")
    return total, det


# ----------------------------------------------------------------------------- calcul principal
def calculer(p: Parametres, reglages: Optional[dict] = None) -> Resultat:
    F = FILIERES[p.filiere]
    fam = F.get("famille", "phyto")
    R = reglages or {}
    alertes: List[Tuple[str, str]] = []
    eh = max(1, int(p.eh))
    if int(p.eh) < 1:
        alertes.append(("erreur", "Le nombre d'équivalents-habitants doit être au moins 1."))

    # ---- modèle
    if fam == "collectif":
        modele = eh
        if eh <= 20:
            alertes.append(("attention", "En dessous de 21 EH, une filière ANC agréée est en général plus adaptée que le collectif."))
        alertes.append(("info", "Collectif : valeurs Irstea/Epnac approximatives, à faire confirmer par le bureau d'études "
                                "(arrêté du 21 juillet 2015)."))
    else:
        modeles = F["modeles"]
        modele = next((m for m in modeles if m >= eh), None)
        if modele is None:
            modele = modeles[-1]
            alertes.append(("erreur", f"Au-delà de {modele} EH, cette filière n'a pas de modèle en ANC. "
                                      f"Le calcul est fait sur {modele} EH ; voir le module collectif."))
        elif modele != eh:
            alertes.append(("info", f"Pas de modèle {eh} EH dans la gamme : modèle {modele} EH retenu."))
    pp = int(p.pp) if p.pp and p.pp > 0 else eh

    exutoire = p.exutoire
    if fam == "collectif" and exutoire == "infiltration":
        alertes.append(("attention", "Collectif : l'infiltration relève d'une étude hydrogéologique ; le calcul retient un rejet au milieu."))
        exutoire = "milieu"

    blocs: List[Bloc] = []
    unites: List[Unite] = []
    ep: Optional[Epandage] = None

    # ---- ouvrages selon la famille
    if fam in ("phyto", "collectif"):
        lits_fh = F.get("lits_fh", 1)
        fv = bloc_filtre("FV" if fam == "phyto" else "E1", "Filtre vertical" if fam == "phyto" else "1er étage",
                         surface_modele(F["fv"], modele), F["lits_fv"], p.w_fv, F["couches_fv"], F["revanche_fv"], p.p_fv, p)
        blocs.append(fv)
        if F.get("fh"):
            fh = bloc_filtre("FH" if fam == "phyto" else "E2", "Filtre horizontal" if fam == "phyto" else "2e étage",
                             surface_modele(F["fh"], modele), lits_fh, p.w_fh, F["couches_fh"], F["revanche_fh"], p.p_fh, p)
            if F.get("pouzzolane"):
                bande = min(max(0.0, p.pouz), fh.L)
                v = bande * fh.w * fh.h_substrat
                fh.couches[0].volume = max(0.0, fh.couches[0].volume - v)
                fh.couches.append(Couche("Pouzzolane", f"7/15 · bande de sortie {fr(bande, 1)} m", fh.h_substrat,
                                         F.get("densite_pouzzolane", 0.95), False, F.get("code_pouzzolane", "G_POUZ"), v))
                fh.bande_pouz = bande
            blocs.append(fh)
        for i, b in enumerate(blocs):
            horiz = fam == "phyto" and i == 1
            z_in = -b.profondeur + (b.h_substrat - 0.05 if horiz else b.h_substrat + 0.10)
            unites.append(Unite(b.code, b.nom, b.out_w, b.out_L, "filtre", False, z_in, -b.profondeur + 0.05,
                                b.surface, b.lits, b.w, b.L, p.g_t, b.bande_pouz))
            if b.h_filtre > p.g_h + 1e-6:
                niv = "attention" if fam == "collectif" else "erreur"
                alertes.append((niv, f"{b.code} : hauteur de filtre {fr(b.h_filtre)} m supérieure à la hauteur de gabion "
                                     f"{fr(p.g_h)} m (relever les gabions ou enterrer davantage)."))
            if b.profondeur > p.g_h:
                alertes.append(("attention", f"{b.code} : la fouille ({fr(b.profondeur)} m) est plus profonde que le gabion."))
    else:
        # prétraitement fosse toutes eaux (sauf micro-station)
        if fam != "microstation":
            vol = 3 if pp <= 5 else 3 + (pp - 5)
            Lf, wf = 1.6 + 0.3 * vol, 1.2 + 0.05 * vol
            unites.append(Unite("FTE", f"Fosse toutes eaux {vol} m³", wf, Lf, "cuve", False, -p.prof_fte, -p.prof_fte - 0.10,
                                volume=vol))
        if fam == "fte_fs":
            S = max(F["surface_min"], F["surface_par_pp"] * pp)
            W = F["largeur"]
            draine = F.get("draine", False)
            unites.append(Unite("FS", "Filtre à sable " + ("drainé" if draine else "non drainé"), W, S / W, "massif",
                                not draine, -(COUCHES_DTU.get("terre", 0.2) + 0.10),
                                (-(0.2 + 0.2 + 0.7 + 0.10) + 0.05) if draine else None, S))
        elif fam == "fte_tertre":
            S = max(F["surface_min"], F["surface_par_pp"] * pp)
            W, L = F["largeur"], S / F["largeur"]
            k = "base_peu_permeable" if p.perm_tertre == "peu" else "base_permeable"
            # fiche SATESE : 4 pièces → base, 5 pièces → base_5, puis + par pièce supplémentaire
            base = F[k] if pp <= 4 else F.get(k + "_5", F[k]) + max(0, pp - 5) * F[k + "_par_pp"]
            m = max(0.0, (-(2 * (W + L)) + math.sqrt(max(0.0, 4 * (W + L) ** 2 - 16 * (W * L - base)))) / 8)
            unites.append(Unite("TERTRE", "Tertre d'infiltration", W + 2 * m, L + 2 * m, "tertre", True, 0.80, None, S,
                                sommet=(W, L)))
        elif fam == "microstation":
            dims = F["dimensions"].get(str(modele), [3.0, 1.6])
            unites.append(Unite("MICRO", f"Micro-station {modele} EH", dims[1], dims[0], "cuve", False,
                                -p.prof_fte, -p.prof_fte - 0.15))
        elif fam == "fte_epandage":
            exutoire = "infiltration"

    # ---- épandage (traitement pour fte_epandage, exutoire sinon)
    if fam in ("fte_epandage", "fte_tertre") or (fam == "fte_fs" and not F.get("draine")):
        exutoire = "aucun"
    besoin_ep = fam == "fte_epandage" or (exutoire == "infiltration" and fam in ("phyto", "microstation", "fte_fs"))
    if besoin_ep:
        ep = calcul_epandage(p, pp, alertes)
        if ep.n:
            traitement = fam == "fte_epandage"
            unites.append(Unite("EP", "Épandage", ep.emp_L, ep.emp_w, "tranchees", True,
                                -p.e_d + p.g_sous, None, ep.l_tot * p.e_w,
                                tranchees=(ep.n, ep.l, p.entr, p.e_w), exutoire=not traitement))
    if exutoire == "milieu":
        alertes.append(("info", "Rejet au milieu superficiel : autorisation du propriétaire ou du gestionnaire de l'exutoire "
                                "et avis du SPANC nécessaires."))

    r = Resultat(p, F, fam, modele, blocs, unites, ep, alertes)
    r.longueurs = _longueurs(r, exutoire)
    _altimetrie(r, exutoire, R)
    _controles(r, R.get("distances") or REGLES_DEFAUT)
    construire_lignes(r, exutoire, R)
    return r


def calcul_epandage(p: Parametres, pp: int, alertes) -> Epandage:
    _, base, extra = PERMEABILITES[p.perm]
    if p.perm == "bad":
        alertes.append(("erreur", "Sol hors plage 15–500 mm/h : l'épandage par tranchées DTU 64.1 n'est pas adapté "
                                  "(voir filtre à sable drainé, tertre ou rejet au milieu)."))
    l_tot = base + max(0, pp - 5) * extra
    if p.l_ligne > 30:
        alertes.append(("attention", "Une ligne d'épandage ne doit pas dépasser 30 m : longueur ramenée à 30 m."))
    l_max = min(30.0, max(3.0, p.l_ligne))
    n = math.ceil(l_tot / l_max) if math.isfinite(l_tot) else 0
    l = l_tot / n if n else 0.0
    if p.e_w < 0.5:
        alertes.append(("attention", "Largeur de tranchée inférieure au minimum DTU de 0,50 m."))
    if p.e_d < 0.6 or p.e_d > 1.0:
        alertes.append(("attention", "Profondeur de tranchée hors de la plage 0,60 à 1,00 m."))
    if p.entr < 1.0:
        alertes.append(("attention", "Entraxe des tranchées inférieur à 1,00 m."))
    g_th = p.g_sous + p.g_sur
    if n and p.e_d - g_th < 0.2:
        alertes.append(("attention", "Moins de 0,20 m de terre végétale au-dessus des graviers d'épandage."))
    if not n:
        return Epandage(pp, l_tot, 0, 0.0, 0, 0, 0, 0, 0, 0, 0, 0)
    return Epandage(pp, l_tot, n, l, l_tot * p.e_w * p.e_d, l_tot * p.e_w * g_th, l_tot * p.e_w * max(0.0, p.e_d - g_th),
                    l_tot * (p.e_w + 0.2), (n - 1) * p.entr + 2, (n - 1) * p.entr + 2,
                    (n - 1) * p.entr + p.e_w, l + 2)


# ----------------------------------------------------------------------------- plan : rectangles et distances
def rect_unite(r: Resultat, u: Unite) -> Optional[geo.Rect]:
    o = (r.p.plan or {}).get("objets", {}).get(u.code)
    if not o:
        return None
    w, L = (u.L, u.w) if o.get("rot") else (u.w, u.L)
    return (float(o["x"]), float(o["y"]), w, L)


def rect_maison(r: Resultat) -> Optional[geo.Rect]:
    m = (r.p.plan or {}).get("maison")
    if not m:
        return None
    return (float(m["x"]), float(m["y"]), float(m.get("w", 10)), float(m.get("h", 8)))


def _longueurs(r: Resultat, exutoire: str) -> Dict[str, float]:
    """Longueurs des liaisons : saisies, ou mesurées sur le plan si demandé."""
    p = r.p
    out: Dict[str, float] = {}
    chaine = ["maison"] + [u.code for u in r.unites]
    for i in range(1, len(chaine)):
        de, vers = chaine[i - 1], chaine[i]
        u = r.unites[i - 1]
        if i == 1:
            v = p.d1
        elif u.exutoire:
            v = p.d3
        else:
            v = p.d2
        if p.dist_plan:
            a = rect_maison(r) if de == "maison" else rect_unite(r, r.unites[i - 2])
            b = rect_unite(r, u)
            if a and b:
                v = round(geo.dist_rect_rect(a, b) + 0.5, 2)   # +0,5 m de raccordement
        out[f"{de}>{vers}"] = v
    if exutoire == "milieu" and r.unites:
        v = p.d3
        rej = (p.plan or {}).get("rejet")
        ru = rect_unite(r, r.unites[-1])
        if p.dist_plan and rej and ru:
            v = round(geo.dist_rect_pt(ru, (rej[0], rej[1])) + 0.5, 2)
        out[f"{r.unites[-1].code}>rejet"] = v
    return out


def _controles(r: Resultat, regles) -> None:
    plan = r.p.plan or {}
    maison = rect_maison(r)
    rects = [(u, rect_unite(r, u)) for u in r.unites]
    if not any(rc for _, rc in rects):
        return
    obstacles = {
        "habitation": [("Habitation", lambda rc: geo.dist_rect_rect(rc, maison))] if maison else [],
        "limite": [(f"Limite {i + 1}", (lambda pts: (lambda rc: geo.dist_rect_polyligne(rc, pts)))([tuple(q) for q in l]))
                   for i, l in enumerate(plan.get("limites", [])) if len(l) >= 2],
        "arbre": [(f"Arbre {i + 1}", (lambda pt: (lambda rc: geo.dist_rect_pt(rc, pt)))(tuple(a)))
                  for i, a in enumerate(plan.get("arbres", []))],
        "captage": [(f"Captage {i + 1}", (lambda pt: (lambda rc: geo.dist_rect_pt(rc, pt)))(tuple(c)))
                    for i, c in enumerate(plan.get("captages", []))],
    }
    for regle in regles:
        cibles = [(u, rc) for u, rc in rects if rc and (regle["de"] == "tout" or (regle["de"] == "infiltration" and u.infiltration))]
        for u, rc in cibles:
            for nom, f in obstacles.get(regle["a"], []):
                d = f(rc)
                r.controles.append(Controle(regle["texte"], f"{u.nom} ↔ {nom}", d, float(regle["min"])))
    for c in r.controles:
        if not c.ok:
            r.alertes.append(("erreur", f"Distance non respectée : {c.objet} = {fr(c.mesure, 1)} m (minimum {fr(c.minimum, 0)} m)."))
    # chevauchements
    tous = ([("Habitation", maison)] if maison else []) + [(u.nom, rc) for u, rc in rects if rc]
    for i in range(len(tous)):
        for j in range(i + 1, len(tous)):
            a, b = tous[i][1], tous[j][1]
            if a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]:
                r.alertes.append(("attention", f"Sur le plan, {tous[i][0]} et {tous[j][0]} se chevauchent."))


# ----------------------------------------------------------------------------- altimétrie
def _altimetrie(r: Resultat, exutoire: str, R: dict) -> None:
    p = r.p
    pdc = float(R.get("pertes_charge_m_par_m", 0.04))
    tn = [p.z_u1, p.z_u2]
    segs: List[Segment] = []
    z_dep, tn_dep, nom_dep = p.z_maison - p.prof_sortie, p.z_maison, "Sortie habitation"
    for i, u in enumerate(r.unites):
        tn_u = p.z_ex if (u.exutoire or i >= 2) else tn[min(i, 1)]
        cle = list(r.longueurs)[i]
        L = r.longueurs[cle]
        pente = p.pente_collecte if i == 0 else (p.pente_rejet if u.exutoire else p.pente_liaison)
        segs.append(Segment(nom_dep, u.nom, L, pente, z_dep, tn_u + u.z_in, tn_dep, tn_u))
        if u.z_out is None:
            break
        z_dep, tn_dep, nom_dep = tn_u + u.z_out, tn_u, u.nom
    if exutoire == "milieu" and r.unites and r.unites[-1].z_out is not None:
        L = r.longueurs.get(f"{r.unites[-1].code}>rejet", p.d3)
        segs.append(Segment(nom_dep, "Point de rejet", L, p.pente_rejet, z_dep, p.z_rejet, tn_dep, p.z_rejet + 0.5))
    for s in segs:
        s.marge = (s.z_depart - s.z_arrivee) - s.longueur * s.pente / 100
        if p.alti:
            s.gravitaire = s.marge >= -1e-6
            if not s.gravitaire:
                s.refoulement = True
                s.hmt = (s.z_arrivee + 0.30) - (s.z_depart - 1.20) + s.longueur * pdc + 1.0
                r.alertes.append(("attention", f"{s.de} → {s.vers} : il manque {fr(-s.marge)} m de dénivelé ; "
                                               f"poste de relevage nécessaire (HMT ≈ {fr(s.hmt, 1)} m)."))
            couv = s.tn_depart - s.z_depart
            if couv < 0.20 and s.de != "Sortie habitation":
                r.alertes.append(("attention", f"Sortie {s.de} : couverture de {fr(couv)} m au-dessus du tuyau (0,20 m minimum conseillé)."))
    if not p.alti and r.famille == "fte_tertre":
        segs[-1].refoulement = True
        segs[-1].hmt = 4.0
        r.alertes.append(("info", "Tertre : alimentation par poste de relevage comptée par défaut (activez l'altimétrie pour vérifier)."))
    r.segments = segs
    r.postes = sum(1 for s in segs if s.refoulement)


# ----------------------------------------------------------------------------- lignes du quantitatif
def construire_lignes(r: Resultat, exutoire: str, R: dict) -> None:
    p, F, fam = r.p, r.filiere, r.famille
    aq = F.get("marque") == "aquatiris"
    blocs, ep = r.blocs, r.ep
    S: Dict[str, List[Ligne]] = {}
    ch = 1 + p.chute / 100
    terre = COUCHES_DTU.get("terre", 0.2)

    def L(lot, des, spec, q, u, orig, dec=2, code=None, qc=None, note=""):
        S.setdefault(lot, []).append(Ligne(des, spec, q, u, orig, dec, code, qc, note))

    ex_tot = 0.0
    remblai_reutil = 0.0
    granulats: Dict[str, List] = {}   # code -> [libellé, m³, t]

    def gran(c: Couche, v: float):
        k = c.code or (c.nom + c.granulo_court)
        g = granulats.setdefault(k, [f"{c.nom} {c.granulo_court}", 0.0, 0.0, c.code])
        g[1] += v
        g[2] += v * c.dens

    # ---------------- filtres plantés (phyto + collectif)
    gab_tot = 0.0
    pts = 0
    if blocs:
        for b in blocs:
            L("Terrassement", f"Fouille {b.nom.lower()}", f"{fr(b.ex_L)} × {fr(b.ex_w)} m sur {fr(b.profondeur)} m",
              b.ex_v, "m³", CALCUL, code="TERR_DEBLAI")
            ex_tot += b.ex_v
            remblai_reutil += (b.ex_w * b.ex_L - b.out_w * b.out_L) * b.profondeur
            gab_tot += b.gab_ml
            det = f"{b.lits - 1} cloison(s) incluse(s)" if b.lits > 1 else "périmètre à l'axe"
            L("Gabions", f"Gabions {b.nom.lower()}", f"H {fr(p.g_h)} × l {fr(p.g_t)} m · {det}", b.gab_ml, "ml", CALCUL)
        modules = math.ceil(gab_tot / p.g_l) + 4 * len(blocs) if p.g_l > 0 else 0
        L("Gabions", "Modules de gabion", f"longueur {fr(p.g_l)} m · +1 par angle", modules, "u", CONFIRMER, 0, "GAB_MODULE")
        r.gabions_modules = modules
        if p.g_remplir:
            v = gab_tot * p.g_h * p.g_t
            L("Gabions", "Pierres de remplissage", f"{fr(v)} m³ · densité {fr(p.g_dens)} t/m³", v * p.g_dens, "t", CALCUL, 1, "GAB_PIERRE")
        # étanchéité + calepinage
        pan = []
        for b in blocs:
            for i in range(b.lits):
                pan.append((f"{b.code}{' lit ' + str(i + 1) if b.lits > 1 else ''}", b.mem_w, b.mem_L))
        r.panneaux_epdm = pan
        m2_epdm, det_e = calepiner(pan, R.get("rouleaux_epdm", [3.05, 4.57, 6.10, 7.62, 9.15, 12.20, 15.25]),
                                   R.get("recouvrement_epdm", 0.15))
        r.calepinage_epdm = det_e
        mem_t = sum(b.mem_a for b in blocs)
        L("Étanchéité", "Membrane EPDM 1,5 mm", f"{len(pan)} panneau(x) · {fr(m2_epdm, 1)} m² commandés après calepinage",
          mem_t, "m²", AGREMENT if aq else CONFIRMER, code="EPDM", qc=m2_epdm, note=" ; ".join(det_e))
        if p.geo_n > 0:
            m2_geo, det_g = calepiner(pan, R.get("rouleaux_geotextile", [2.0, 4.0, 5.25]), R.get("recouvrement_geotextile", 0.30))
            r.calepinage_geo = det_g
            L("Étanchéité", "Géotextile anti-poinçonnement", f"{p.geo_n} couche(s) · {fr(m2_geo * p.geo_n, 1)} m² commandés",
              mem_t * p.geo_n, "m²", CALCUL, code="GEOTEX", qc=m2_geo * p.geo_n, note=" ; ".join(det_g))
        for b in blocs:
            for c in b.couches:
                spec = c.granulo if c.nom == "Pouzzolane" else f"{c.granulo} · ép. {fr(c.ep)} m"
                L("Granulats", f"{c.nom} {c.granulo_court} — {b.code}", spec, c.volume, "m³", AGREMENT if c.ok else CONFIRMER)
                gran(c, c.volume)

        fv = blocs[0]
        if fam == "collectif":
            pts = fv.lits * max(1, math.ceil(fv.s_lit / 50))
        elif aq:
            pts = fv.lits * (1 if fv.s_lit <= 8 else 2)
        else:
            pts = min(4, max(1, math.ceil(fv.surface / 8)))
        alim = pts * (fv.w / 2 + 0.5) + (fv.inner_w if fv.lits > 1 else 0)
        if fam == "collectif" and len(blocs) > 1:
            e2 = blocs[1]
            alim += e2.lits * e2.L          # rampes de répartition du 2e étage
        dr_lignes = [max(1, math.ceil(b.w / max(0.3, p.dr_sp))) for b in blocs]
        drains_fv = fv.lits * dr_lignes[0] * max(0.5, fv.L - 0.2)
        coll = sum(b.lits * b.w for b in blocs)
        chem = fv.lits * dr_lignes[0]
        L("Réseaux", "PVC DN 100 — alimentation, collecteurs, cheminées", "internes aux filtres",
          (alim + coll + chem * (p.g_h + 0.3)) * ch, "ml", CALCUL, 1, "PVC_100")
        L("Réseaux", "Drain fendu DN 100 — fond " + fv.code, f"{fv.lits} lit(s) × {dr_lignes[0]} ligne(s) · fentes vers le bas, pente 0,5 %",
          drains_fv * ch, "ml", AGREMENT if aq else CALCUL, 1, "DRAIN_100")
        if len(blocs) > 1:
            b2 = blocs[1]
            q = (b2.w * 2 if fam == "phyto" else b2.lits * dr_lignes[1] * max(0.5, b2.L - 0.2))
            L("Réseaux", f"Drain fendu DN 100 — {b2.code}", "diffusion en tête + reprise en sortie" if fam == "phyto" else
              f"{b2.lits} lit(s) × {dr_lignes[1]} ligne(s)", q * ch, "ml", CALCUL, 1, "DRAIN_100")
            chem += b2.lits * dr_lignes[1] if fam == "collectif" else 0
        L("Réseaux", "Cheminées d'aération DN 100 + chapeau", "1 par ligne de drain", chem, "u", CALCUL if aq else CONFIRMER, 0, "CHEMINEE")
        L("Réseaux", "Coudes DN 100", "cheminées + changements de direction", chem + 4, "u", CONFIRMER, 0, "COUDE_100")
        L("Réseaux", "Tés DN 100", "piquages collecteurs et alimentation",
          fv.lits * max(0, dr_lignes[0] - 1) + max(0, pts - 1) + (1 if len(blocs) > 1 else 0), "u", CONFIRMER, 0, "TE_100")
        # regards / équipements
        if fam == "collectif":
            L("Regards et équipements", "Dégrilleur", "en tête de station", 1, "u", CONFIRMER, 0, "DEGRILLEUR")
            L("Regards et équipements", "Dispositifs de bâchée (chasse / siphon)", "1 par étage", len(blocs), "u", CONFIRMER, 0, "BACHEE")
            L("Regards et équipements", "Regards de répartition entre lits", "1 par étage", len(blocs), "u", CONFIRMER, 0, "REGARD_DIST")
            L("Regards et équipements", "Regard de sortie / autosurveillance", "", 1, "u", CONFIRMER, 0, "REGARD_SORTIE")
        elif aq:
            L("Regards et équipements", "Regard de distribution DIG-01", "PE 0,55 × 0,55 × 0,41 m · 1 entrée, 2 sorties", 1, "u", AGREMENT, 0, "REGARD_DIST")
            L("Regards et équipements", "Répartiteurs TOB-03", "PE 0,80 × 0,45 m", pts, "u", CONFIRMER, 0, "REPARTITEUR")
            L("Regards et équipements", "Regard de sortie COL-01", "PE 0,40 × 0,40 m, fond en cunette", len(blocs), "u",
              CONFIRMER if len(blocs) > 1 else AGREMENT, 0, "REGARD_SORTIE")
            if r.modele >= F.get("chasse_a_partir_de", 99):
                L("Regards et équipements", "Dispositif de bâchée", "chasse flotteur 30 L, auget ou siphon 100 L", 1, "u", AGREMENT, 0, "BACHEE")
            L("Regards et équipements", "Grille de protection maille 5 × 5 cm", "sur les lits FV, 0,30 m sous la surface", fv.surface, "m²", AGREMENT, code="GRILLE")
        else:
            L("Regards et équipements", "Points d'alimentation FV", "répartis sur la surface du filtre", pts, "u", CONFIRMER, 0, "REPARTITEUR")
            L("Regards et équipements", "Boîte de jonction béton 33 cm + couvercle", "entrée du filtre horizontal", 1, "u", AGREMENT, 0, "BOITE_JONCTION")
            L("Regards et équipements", "Regard de sortie avec régulation de niveau", "niveau d'eau 0,10 m sous la surface FH", 1, "u", AGREMENT, 0, "REGARD_REGUL")
        dens = F.get("plantes_m2", p.pl_dens)
        L("Plantation", f"Roseaux Phragmites australis — {fv.code}", f"{fr(dens, 0)} plants/m² sur {fr(fv.surface, 1)} m²",
          math.ceil(fv.surface * dens), "u", AGREMENT if fam == "phyto" else CONFIRMER, 0, "PLANTE_ROSEAU")
        if len(blocs) > 1:
            b2 = blocs[1]
            code = "PLANTE_HELO" if fam == "phyto" else "PLANTE_ROSEAU"
            L("Plantation", ("Hélophytes" if fam == "phyto" else "Roseaux Phragmites australis") + f" — {b2.code}",
              f"{fr(dens, 0)} plants/m² sur {fr(b2.surface, 1)} m²", math.ceil(b2.surface * dens), "u",
              AGREMENT if F.get("fh_confirme") else CONFIRMER, 0, code)
        if fam == "collectif":
            v = r.modele * p.debit_eh / 1000
            s1 = fv.s_lit
            ch1 = v / s1
            dco = r.modele * p.dco_eh / s1
            L("Vérifications", "Volume journalier", f"{r.modele} EH × {fr(p.debit_eh, 0)} L", v, "m³/j", INFO)
            L("Vérifications", "Charge hydraulique — lit en service du 1er étage", f"repère {fr(F.get('charge_hydro_max', 0.37))} m/j", ch1, "m/j", INFO, 3)
            L("Vérifications", "Charge organique — lit en service du 1er étage", f"repère {fr(F.get('charge_dco_max', 300), 0)} g DCO/m²/j", dco, "g/m²/j", INFO, 0)
            if len(blocs) > 1:
                L("Vérifications", "Charge hydraulique — lit en service du 2e étage", "", v / blocs[1].s_lit, "m/j", INFO, 3)
            L("Vérifications", "Volume d'une bâchée (3 cm sur un lit du 1er étage)", "", s1 * 0.03, "m³", INFO)
            if ch1 > F.get("charge_hydro_max", 0.37) * 1.05:
                r.alertes.append(("attention", f"Charge hydraulique de {fr(ch1, 2)} m/j sur le lit en service : au-dessus du repère "
                                               f"de {fr(F.get('charge_hydro_max', 0.37))} m/j (eaux claires parasites ?)."))
            if dco > F.get("charge_dco_max", 300) * 1.05:
                r.alertes.append(("attention", f"Charge organique de {fr(dco, 0)} g DCO/m²/j au-dessus du repère."))

    # ---------------- fosse toutes eaux / micro-station
    for u in r.unites:
        if u.code == "FTE":
            vol = int(u.volume)
            tailles = [3, 4, 5, 6, 8, 10]
            t = next((x for x in tailles if x >= vol), 10)
            prof = p.prof_fte + 1.6
            v = (u.w + 0.6) * (u.L + 0.6) * prof
            L("Terrassement", "Fouille fosse toutes eaux", f"{fr(u.L + 0.6)} × {fr(u.w + 0.6)} m sur {fr(prof)} m", v, "m³", CALCUL, code="TERR_DEBLAI")
            ex_tot += v
            remblai_reutil += v - u.w * u.L * prof
            L("Prétraitement", f"Fosse toutes eaux {vol} m³", f"{vol} m³ requis pour {pp_de(r)} pièces principales (3 m³ jusqu'à 5, +1 m³ par pièce)",
              1, "u", DTU, 0, f"FTE_{t}")
            L("Prétraitement", "Lit de pose sable", "0,10 m sous la fosse", (u.w + 0.6) * (u.L + 0.6) * 0.1 * 1.6, "t", CALCUL, 1, "G_SABLE_POSE")
            L("Prétraitement", "Ventilation secondaire PVC DN 100", f"{fr(p.ventil_l, 1)} m jusqu'au faîtage", p.ventil_l * ch, "ml", DTU, 1, "PVC_100")
            L("Prétraitement", "Extracteur de ventilation", "au-dessus du faîtage", 1, "u", DTU, 0, "VENTIL_EXTRACTEUR")
            L("Prétraitement", "Coudes DN 100 (ventilation)", "", 2, "u", CALCUL, 0, "COUDE_100")
        if u.code == "MICRO":
            prof = p.prof_fte + 1.9
            v = (u.w + 0.6) * (u.L + 0.6) * prof
            L("Terrassement", "Fouille micro-station", f"{fr(u.L + 0.6)} × {fr(u.w + 0.6)} m sur {fr(prof)} m", v, "m³", CONFIRMER, code="TERR_DEBLAI")
            ex_tot += v
            remblai_reutil += v - u.w * u.L * prof
            L("Traitement", f"Micro-station agréée {r.modele} EH", "modèle et dimensions à préciser selon le fabricant", 1, "u", CONFIRMER, 0, "MICRO")
            L("Traitement", "Lit de pose sable", "0,10 m", (u.w + 0.6) * (u.L + 0.6) * 0.1 * 1.6, "t", CALCUL, 1, "G_SABLE_POSE")
            L("Traitement", "Câble d'alimentation électrique", "tableau → coffret", (r.longueurs.get(f"maison>MICRO", p.d1) + 5), "ml", CALCUL, 1, "CABLE_ELEC")
            L("Traitement", "Ventilation PVC DN 100", "", p.ventil_l * ch, "ml", CONFIRMER, 1, "PVC_100")
            L("Regards et équipements", "Regard de prélèvement en sortie", "", 1, "u", CONFIRMER, 0, "REGARD_SORTIE")

        # ---------------- filtres à sable / tertre
        if u.code == "FS":
            draine = F.get("draine", False)
            W, Lf = u.w, u.L
            S_fs = u.surface
            h = terre + 0.20 + 0.70 + (0.10 if draine else 0)
            v = S_fs * h
            L("Terrassement", "Fouille du filtre à sable", f"{fr(Lf)} × {fr(W)} m sur {fr(h)} m", v, "m³", DTU, code="TERR_DEBLAI")
            ex_tot += v
            for c in _couches(COUCHES_DTU.get("fs", [])):
                c.volume = S_fs * c.ep
                L("Granulats", f"{c.nom} {c.granulo_court} — filtre à sable", f"{c.granulo} · ép. {fr(c.ep)} m", c.volume, "m³", DTU)
                gran(c, c.volume)
            if draine:
                cd = COUCHES_DTU.get("fs_drainage")
                c = _couches([cd])[0]
                c.volume = S_fs * c.ep
                L("Granulats", "Graviers de drainage 10/40 — filtre à sable", "ép. 0,10 m sous la géogrille", c.volume, "m³", DTU)
                gran(c, c.volume)
                L("Traitement", "Géogrille de séparation", "entre graviers de drainage et sable", S_fs, "m²", DTU, code="GEOGRILLE")
                L("Traitement", "Drains de collecte DN 100", "4 lignes minimum, fentes vers le bas", 4 * Lf * ch, "ml", DTU, 1, "DRAIN_100")
                L("Regards et équipements", "Regard de collecte", "", 1, "u", DTU, 0, "REGARD_SORTIE")
            L("Traitement", "Géotextile sur graviers", "débord 0,10 m de chaque côté", (W + 0.2) * (Lf + 0.2), "m²", DTU, code="GEOTEX",
              qc=(W + 0.2) * (Lf + 0.2) * 1.1)
            n_t = int((W - 1) // 1) + 1
            L("Traitement", "Tuyaux d'épandage DN 100 CR4 (répartition)", f"{n_t} lignes de {fr(Lf, 1)} m, entraxe 1 m, fentes vers le bas",
              n_t * Lf * ch, "ml", DTU, 1, "TUYAU_EPANDAGE")
            L("Traitement", "PVC DN 100 plein (répartition et bouclage)", "", (2 * W + 2) * ch, "ml", DTU, 1, "PVC_100")
            L("Traitement", "Terre végétale de recouvrement", f"ép. {fr(terre)} m", S_fs * terre, "m³", DTU, code="TERRE_REGALAGE")
            remblai_reutil += S_fs * terre
            L("Regards et équipements", "Regard de répartition", "", 1, "u", DTU, 0, "REGARD_REPART")
            L("Regards et équipements", "Regard de bouclage", "", 1, "u", DTU, 0, "REGARD_BOUCL")
        if u.code == "TERTRE":
            W, Ls = u.sommet
            S_s = W * Ls
            base = u.w * u.L
            hm = 0.90
            v_massif = hm / 3 * (S_s + base + math.sqrt(S_s * base))
            gr = S_s * 0.20
            L("Terrassement", "Décapage de l'emprise du tertre", f"{fr(u.L)} × {fr(u.w)} m sur 0,10 m", base * 0.1, "m³", CONFIRMER, code="TERR_DEBLAI")
            ex_tot += base * 0.1
            c_gr, c_sa = _couches(COUCHES_DTU.get("fs", []))
            c_gr.volume, c_sa.volume = gr, max(0.0, v_massif - gr)
            L("Granulats", "Graviers lavés 10/40 — tertre", "ép. 0,20 m au sommet", gr, "m³", DTU)
            L("Granulats", "Sable siliceux lavé 0/4 — tertre", f"massif de {fr(hm)} m, talus 30° maxi", c_sa.volume, "m³", CONFIRMER)
            gran(c_gr, gr)
            gran(c_sa, c_sa.volume)
            L("Traitement", "Géotextile (sommet et talus)", "débord 0,10 m", base * 1.05, "m²", CONFIRMER, code="GEOTEX", qc=base * 1.15)
            n_t = int((W - 1) // 1) + 1
            L("Traitement", "Tuyaux d'épandage DN 100 CR4 (répartition)", f"{n_t} lignes de {fr(Ls, 1)} m, entraxe 1 m",
              n_t * Ls * ch, "ml", DTU, 1, "TUYAU_EPANDAGE")
            L("Traitement", "PVC DN 100 plein (répartition et bouclage)", "", (2 * W + 2) * ch, "ml", DTU, 1, "PVC_100")
            L("Traitement", "Terre végétale non argileuse", "0,20 m maximum", base * terre, "m³", DTU, code="TERRE_REGALAGE")
            L("Regards et équipements", "Boîte de répartition", "", 1, "u", DTU, 0, "REGARD_REPART")
            L("Regards et équipements", "Boîte de bouclage", "", 1, "u", DTU, 0, "REGARD_BOUCL")

    # ---------------- épandage
    if ep and ep.n:
        lot = "Épandage"
        L("Terrassement", "Fouille tranchées d'épandage", f"{ep.n} × {fr(ep.l, 1)} m × {fr(p.e_w)} × {fr(p.e_d)} m", ep.ex_v, "m³", DTU, code="TERR_DEBLAI")
        ex_tot += ep.ex_v
        remblai_reutil += ep.tv_v
        c = Couche("Graviers lavés", "10/40", p.g_sous + p.g_sur, 1.5, True, "G_1040", ep.gr_v)
        L("Granulats", "Graviers lavés 10/40 — épandage", f"{fr(p.g_sous)} m sous + {fr(p.g_sur)} m sur tuyau", ep.gr_v, "m³", DTU)
        gran(c, ep.gr_v)
        L(lot, "Longueur totale de tranchées", f"{ep.pp} pièces principales", ep.l_tot, "ml", DTU, 1)
        L(lot, "Lignes d'épandage", f"{fr(ep.l, 1)} m chacune, entraxe {fr(p.entr)} m", ep.n, "u", DTU, 0)
        L(lot, "Tuyau d'épandage DN 100 perforé", "orifices ≥ 5 mm vers le bas", ep.l_tot * ch, "ml", DTU, 1, "TUYAU_EPANDAGE")
        L(lot, "PVC DN 100 plein — répartition et bouclage", "", (ep.distrib + ep.bouclage) * ch, "ml", CALCUL, 1, "PVC_100")
        L(lot, "Géotextile sur graviers", "largeur tranchée + 0,20 m", ep.geo, "m²", DTU, code="GEOTEX", qc=ep.geo * 1.1)
        L(lot, "Terre végétale de recouvrement (reprise des déblais)", "", ep.tv_v, "m³", DTU, code="TERRE_REGALAGE")
        L(lot, "Emprise de la zone", f"{fr(ep.emp_L, 1)} × {fr(ep.emp_w, 1)} m", ep.emp_L * ep.emp_w, "m²", CALCUL, 1)
        L("Regards et équipements", "Regard de répartition épandage", "", 1, "u", DTU, 0, "REGARD_REPART")
        L("Regards et équipements", "Regard de bouclage épandage", "", 1, "u", DTU, 0, "REGARD_BOUCL")

    # ---------------- réseaux de liaison (gravitaires / refoulement) + tranchées
    grav_l, tr_v, sable_t = 0.0, 0.0, 0.0
    for s in r.segments:
        if s.refoulement:
            L("Relevage", f"Poste de relevage — {s.de} → {s.vers}", f"HMT ≈ {fr(s.hmt, 1)} m · débit ≈ {fr(R.get('debit_pompe_m3h', 6), 0)} m³/h",
              1, "u", CONFIRMER, 0, "POSTE_RELEVAGE")
            L("Relevage", "Canalisation de refoulement PEHD Ø 40/50", f"{fr(s.longueur, 1)} m", s.longueur * ch, "ml", CALCUL, 1, "REFOULEMENT_PE")
            L("Relevage", "Coffret électrique + alarme de niveau", "", 1, "u", CONFIRMER, 0, "COFFRET_ALARME")
            L("Relevage", "Câble électrique sous gaine", "tableau → poste", s.longueur + p.d1 + 5, "ml", CALCUL, 1, "CABLE_ELEC")
            prof = p.tr_prof
        else:
            grav_l += s.longueur
            prof = ((s.tn_depart - s.z_depart) + (s.tn_arrivee - s.z_arrivee)) / 2 + p.lit_pose if p.alti else p.tr_prof
        prof = max(0.3, prof)
        tr_v += s.longueur * p.tr_largeur * prof
        sable_t += s.longueur * p.tr_largeur * (p.lit_pose + 0.20) * 1.6
    if grav_l > 0:
        detail = " · ".join(f"{s.de} → {s.vers} {fr(s.longueur, 1)} m" for s in r.segments if not s.refoulement)
        L("Réseaux", "PVC DN 100 CR8 plein — liaisons", detail, grav_l * ch, "ml", CALCUL, 1, "PVC_100")
    if r.segments:
        L("Terrassement", "Tranchées des réseaux de liaison", f"largeur {fr(p.tr_largeur)} m · profondeur {'selon altimétrie' if p.alti else fr(p.tr_prof) + ' m'}",
          tr_v, "m³", CALCUL, code="TERR_DEBLAI")
        ex_tot += tr_v
        L("Réseaux", "Sable de pose et d'enrobage", f"lit {fr(p.lit_pose)} m + enrobage", sable_t, "t", CALCUL, 1, "G_SABLE_POSE")
        remblai_reutil += max(0.0, tr_v - sable_t / 1.6)

    # ---------------- terrassement : totaux
    L("Terrassement", "Total déblais en place", "", ex_tot, "m³", CALCUL)
    L("Terrassement", "Remblais réutilisant les déblais", "remblai autour des ouvrages, tranchées, recouvrements", remblai_reutil, "m³", CALCUL)
    exc = max(0.0, ex_tot - remblai_reutil) * p.foi
    L("Terrassement", "Excédent à évacuer (foisonné)", f"coef. {fr(p.foi)}", exc, "m³", CALCUL, code="EVAC")

    # ---------------- commande granulats
    t_tot = 0.0
    for k, (lib, v, t, code) in granulats.items():
        t_tot += t
        L("Granulats", f"Commande : {lib}", f"{fr(v)} m³", t, "t", CALCUL, 1, code)

    r.sections = [(lot, S[lot]) for lot in ORDRE_LOTS if lot in S]
    r.gabions_ml = gab_tot
    r.granulats_t = t_tot
    r.deblais_m3 = ex_tot
    r.points_alim = pts
    r.surface_plantee = sum(b.surface for b in blocs)
    r.surface_traitement = sum(u.surface for u in r.unites if not u.exutoire)
    r.emprise = sum(u.w * u.L for u in r.unites)


def pp_de(r: Resultat) -> int:
    return int(r.p.pp) if r.p.pp and r.p.pp > 0 else int(r.p.eh)


HYPOTHESES = [
    "Aquatiris : 2 m²/EH de filtre vertical en 2 lits alternés, et 2 m²/EH de filtre horizontal pour la version FV + FH "
    "(avis d'agrément 2011-022 modifié, 2018). Couches FV : sable 0,10 m, gravillons 4/8 0,30 m, graviers 10/20 0,20 m, revanche 0,20 m.",
    "Phytostation : surfaces FV / FH du guide d'utilisation 3 à 18 EH (oct. 2018). Couches FV : 4/10 0,40 m, 16/22 0,15 m, "
    "20/31,5 0,15 m, revanche 0,30 m. FH : 4/10 0,50 m, revanche 0,10 m, pouzzolane 7/15 en sortie.",
    "Fosse toutes eaux : 3 m³ jusqu'à 5 pièces principales, +1 m³ par pièce supplémentaire (arrêté du 7 septembre 2009).",
    "Filtres à sable et tertre : 5 m de large, 20 m² minimum, +5 m² par pièce au-delà de 4 ; sable 0,70 m, graviers 10/40 0,20 m, "
    "terre végétale 0,20 m ; base du tertre 60 / 70 m² (sol perméable) ou 80 / 90 m² (peu perméable) pour 4 / 5 pièces, "
    "puis +10 / +20 m² par pièce (fiche SATESE 37, à confirmer).",
    "Épandage : 45 m jusqu'à 5 pièces principales puis 15 m par pièce en sol de 30 à 500 mm/h ; 60 à 90 m puis 20 à 30 m par pièce "
    "entre 15 et 30 mm/h. Lignes de 30 m maximum, tranchées de 0,50 m minimum.",
    "Collectif : 1,2 m²/EH au 1er étage en 3 lits, 0,8 m²/EH au 2e étage en 2 lits, charge hydraulique repère 0,37 m/j, "
    "300 g DCO/m²/j sur le lit en service (Irstea/Epnac, à confirmer).",
    "Micro-station : dimensions génériques, à remplacer par la fiche du modèle agréé retenu.",
    "Gabions posés sur le fond de fouille, membrane EPDM remontée sur la face intérieure jusqu'en tête puis rabattue. "
    "Un lit = une membrane, calepinée sur les largeurs de rouleaux des réglages.",
    "Altimétrie : poste de relevage proposé quand le dénivelé disponible est inférieur à la pente demandée ; "
    "HMT = dénivelé + pertes de charge linéaires + 1 m.",
    "Les raccords, les points d'alimentation et les valeurs marquées « À confirmer » sont des estimations à caler sur les fiches de pose.",
    "Transport des granulats : rotations de camion = tonnage ÷ charge utile ; coût = rotations × (aller-retour × coût au km + forfait). "
    "Distance à vol d'oiseau multipliée par le facteur route des réglages (estimation).",
    "Étude de sol : test Porchet à niveau constant (K = volume ÷ (surface mouillée × durée)) ou variable ; moyenne des trous. "
    "Ne remplace pas une étude de sol complète.",
    "Fond IGN, cadastre et adresses : services gratuits de l'IGN (Géoplateforme) et de la Base Adresse Nationale.",
    "Lecture du plan, assistant et mémoire technique par l'IA Gemini : estimations à vérifier systématiquement.",
    "Les données des filières sont dans phytoquant/data/filieres.json ; vos prix et réglages sont modifiables dans le logiciel.",
]

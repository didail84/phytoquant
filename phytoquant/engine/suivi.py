"""Suivi prévu / réalisé d'un chantier : heures et achats réels, écarts de marge expliqués, import du pointage."""
from __future__ import annotations

import csv
import datetime as dt
import io
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .calcul import fr
from .chiffrage import Chiffrage

NON_AFFECTE = "Non affecté"


@dataclass
class LotSuivi:
    lot: str
    heures_prevues: float = 0.0
    heures_reelles: float = 0.0
    mo_prevue: float = 0.0
    mo_reelle: float = 0.0
    achats_prevus: float = 0.0
    achats_reels: float = 0.0

    @property
    def cout_prevu(self) -> float:
        return self.mo_prevue + self.achats_prevus

    @property
    def cout_reel(self) -> float:
        return self.mo_reelle + self.achats_reels

    @property
    def ecart(self) -> float:
        return self.cout_reel - self.cout_prevu

    @property
    def depassement(self) -> float:
        """Dépassement constaté : seules les parties déjà saisies comptent (un lot en cours n'est pas une économie)."""
        d = 0.0
        if self.heures_reelles:
            d += max(0.0, self.mo_reelle - self.mo_prevue)
        if self.achats_reels:
            d += max(0.0, self.achats_reels - self.achats_prevus)
        if not self.cout_prevu and (self.heures_reelles or self.achats_reels):
            d = self.cout_reel
        return d

    @property
    def consomme(self) -> float:
        return self.cout_reel / self.cout_prevu if self.cout_prevu else 0.0


@dataclass
class Suivi:
    lots: List[LotSuivi]
    prix_vente: float
    cout_prevu: float
    cout_reel: float
    heures_prevues: float
    heures_reelles: float
    avancement_heures: float
    explications: List[str] = field(default_factory=list)

    @property
    def resultat_prevu(self) -> float:
        return self.prix_vente - self.cout_prevu

    @property
    def resultat_reel(self) -> float:
        """Résultat estimé à terminaison : prévu moins les dépassements déjà constatés."""
        return self.prix_vente - self.cout_prevu - sum(x.depassement for x in self.lots)


def suivre(ch: Chiffrage, realise: dict, taux_horaire: float) -> Suivi:
    lots: Dict[str, LotSuivi] = {}

    def lot(n):
        n = n or NON_AFFECTE
        if n not in lots:
            lots[n] = LotSuivi(n)
        return lots[n]

    for l in ch.lignes:
        x = lot(l.lot)
        x.heures_prevues += l.heures
        x.mo_prevue += l.main_oeuvre
        x.achats_prevus += l.fournitures + l.materiel
    if ch.total_locations:
        lot("Locations").achats_prevus += ch.total_locations
    for h in realise.get("heures", []):
        try:
            hh = float(h.get("heures") or 0)
            taux = float(h.get("taux") or 0) or taux_horaire
        except (TypeError, ValueError):
            continue
        x = lot(h.get("lot"))
        x.heures_reelles += hh
        x.mo_reelle += hh * taux
    for a in realise.get("achats", []):
        try:
            m = float(a.get("montant") or 0)
        except (TypeError, ValueError):
            continue
        lot(a.get("lot")).achats_reels += m
    ordre = [l.lot for l in lots.values()]
    ls = sorted(lots.values(), key=lambda x: ordre.index(x.lot))
    cp = ch.debourse_sec
    cr = sum(x.cout_reel for x in ls)
    hp = sum(x.heures_prevues for x in ls)
    hr = sum(x.heures_reelles for x in ls)
    s = Suivi(ls, ch.prix_vente_ht, cp, cr, hp, hr, hr / hp if hp else 0.0)
    exp = []
    for x in sorted(ls, key=lambda x: -x.depassement):
        if x.depassement < 1:
            continue
        morceaux = []
        dh = x.heures_reelles - x.heures_prevues
        if x.heures_reelles and dh > 0.25:
            morceaux.append(f"+{fr(dh, 1)} h de main-d'œuvre (+{fr(x.mo_reelle - x.mo_prevue, 0)} €)")
        da = x.achats_reels - x.achats_prevus
        if x.achats_reels and da >= 1:
            morceaux.append(f"achats +{fr(da, 0)} €")
        exp.append(f"{x.lot} : dépassement de {fr(x.depassement, 0)} €" + (f" ({', '.join(morceaux)})" if morceaux else ""))
    if any(x.lot == NON_AFFECTE and (x.heures_reelles or x.achats_reels) for x in ls):
        exp.append("Des heures ou achats ne sont rattachés à aucun lot : affectez-les pour une analyse plus précise.")
    s.explications = exp
    return s


# ----------------------------------------------------------------------------- import du pointage
COLONNES = {
    "date": ["date", "jour", "horodateur", "horodatage"],
    "nom": ["nom", "salarié", "salarie", "ouvrier", "personne", "employé", "employe", "intervenant"],
    "heures": ["heures", "heure", "durée", "duree", "nb heures", "nombre d'heures", "temps"],
    "lot": ["lot", "tâche", "tache", "poste", "activité", "activite", "travaux"],
    "chantier": ["chantier", "affaire", "référence", "reference", "client"],
}


def _colonne(entetes: List[str], cle: str) -> Optional[int]:
    for i, e in enumerate(entetes):
        e = (e or "").strip().lower()
        if any(e == c or e.startswith(c) for c in COLONNES[cle]):
            return i
    for i, e in enumerate(entetes):
        e = (e or "").strip().lower()
        if any(c in e for c in COLONNES[cle]):
            return i
    return None


def _heures(v) -> float:
    if v is None:
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, dt.time):
        return v.hour + v.minute / 60
    if isinstance(v, dt.timedelta):
        return v.total_seconds() / 3600
    t = str(v).strip().lower().replace(",", ".")
    if "h" in t:
        a, _, b = t.partition("h")
        try:
            return float(a or 0) + (float(b) / 60 if b.strip() else 0)
        except ValueError:
            return 0.0
    if ":" in t:
        a, b = t.split(":")[:2]
        try:
            return float(a) + float(b) / 60
        except ValueError:
            return 0.0
    try:
        return float(t)
    except ValueError:
        return 0.0


def importer_pointage(lignes: List[List], filtre_chantier: str = "") -> Tuple[List[dict], str]:
    """Lit un tableau (1re ligne = en-têtes). Renvoie les heures et un compte rendu."""
    if not lignes:
        return [], "Fichier vide."
    ent = [str(x or "") for x in lignes[0]]
    ix = {k: _colonne(ent, k) for k in COLONNES}
    if ix["heures"] is None:
        return [], "Colonne des heures introuvable (en-tête « Heures » ou « Durée » attendu)."
    out, ignorees = [], 0
    f = filtre_chantier.strip().lower()
    for row in lignes[1:]:
        if not row or all(c in (None, "") for c in row):
            continue
        get = lambda k: row[ix[k]] if ix[k] is not None and ix[k] < len(row) else None
        if f and ix["chantier"] is not None and f not in str(get("chantier") or "").lower():
            ignorees += 1
            continue
        h = _heures(get("heures"))
        if h <= 0:
            continue
        d = get("date")
        if isinstance(d, (dt.date, dt.datetime)):
            d = d.strftime("%Y-%m-%d")
        out.append({"date": str(d or "")[:10], "nom": str(get("nom") or ""), "heures": round(h, 2),
                    "lot": str(get("lot") or "")})
    msg = f"{len(out)} ligne(s) d'heures importée(s)"
    if ignorees:
        msg += f", {ignorees} ligne(s) d'autres chantiers ignorée(s)"
    return out, msg + "."


def lire_csv(texte: str) -> List[List]:
    sep = ";" if texte.count(";") >= texte.count(",") else ","
    return [r for r in csv.reader(io.StringIO(texte), delimiter=sep)]

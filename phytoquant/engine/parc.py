"""Parc des installations réalisées : fiches, interventions, contrats d'entretien et échéances."""
from __future__ import annotations

import datetime as dt
import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

from .calcul import FILIERES

TYPES_INTERVENTION = ["Mise en service", "Entretien", "Faucardage", "Curage", "Vidange", "Contrôle SPANC",
                      "Analyse", "Dépannage", "Autre"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS installations(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  client TEXT, adresse TEXT, commune TEXT, telephone TEXT, email TEXT,
  filiere TEXT, eh INTEGER, date_mes TEXT, reference TEXT, notes TEXT, projet_json TEXT,
  cree_le TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS interventions(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  installation_id INTEGER REFERENCES installations(id) ON DELETE CASCADE,
  date TEXT, type TEXT, description TEXT, duree_h REAL, intervenant TEXT);
CREATE TABLE IF NOT EXISTS analyses(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  installation_id INTEGER REFERENCES installations(id) ON DELETE CASCADE,
  date TEXT, point TEXT, dbo5 REAL, dco REAL, mes REAL, ntk REAL, nh4 REAL, pt REAL, ph REAL, labo TEXT, commentaire TEXT);
CREATE TABLE IF NOT EXISTS rapports(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  installation_id INTEGER REFERENCES installations(id) ON DELETE CASCADE,
  intervention_id INTEGER, date TEXT, type TEXT, donnees_json TEXT, dossier TEXT, pdf TEXT);
CREATE TABLE IF NOT EXISTS contrats(
  installation_id INTEGER PRIMARY KEY REFERENCES installations(id) ON DELETE CASCADE,
  actif INTEGER DEFAULT 1, periodicite_mois INTEGER DEFAULT 12, prix_annuel REAL DEFAULT 0,
  date_debut TEXT, contenu TEXT);
"""


@dataclass
class Echeance:
    installation_id: int
    client: str
    commune: str
    type: str
    date: dt.date
    detail: str

    @property
    def en_retard(self) -> bool:
        return self.date < dt.date.today()


def _d(s: Optional[str]) -> Optional[dt.date]:
    if not s:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return dt.datetime.strptime(str(s)[:10], fmt).date()
        except ValueError:
            pass
    return None


def _ajout_mois(d: dt.date, n: int) -> dt.date:
    m = d.month - 1 + n
    y = d.year + m // 12
    m = m % 12 + 1
    jour = min(d.day, [31, 29 if y % 4 == 0 and (y % 100 or y % 400 == 0) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1])
    return dt.date(y, m, jour)


class Parc:
    def __init__(self, chemin: Path):
        self.chemin = Path(chemin)
        self.db = sqlite3.connect(str(self.chemin))
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.executescript(SCHEMA)
        for col, typ in (("lat", "REAL"), ("lon", "REAL")):
            if col not in self.colonnes("installations"):
                self.db.execute(f"ALTER TABLE installations ADD COLUMN {col} {typ}")
        self.db.commit()

    def colonnes(self, table: str) -> List[str]:
        return [r[1] for r in self.db.execute(f"PRAGMA table_info({table})")]

    # --- installations
    def installations(self, filtre: str = "") -> List[sqlite3.Row]:
        q = "SELECT * FROM installations"
        args = ()
        if filtre:
            q += " WHERE client LIKE ? OR commune LIKE ? OR reference LIKE ? OR filiere LIKE ?"
            f = f"%{filtre}%"
            args = (f, f, f, f)
        return self.db.execute(q + " ORDER BY date_mes DESC, client", args).fetchall()

    def installation(self, iid: int) -> Optional[sqlite3.Row]:
        return self.db.execute("SELECT * FROM installations WHERE id=?", (iid,)).fetchone()

    def enregistrer(self, d: dict, iid: Optional[int] = None) -> int:
        cols = ["client", "adresse", "commune", "telephone", "email", "filiere", "eh", "date_mes", "reference", "notes", "projet_json",
                "lat", "lon"]
        if iid:
            ancien = self.installation(iid)
            for c in ("lat", "lon"):
                if d.get(c) is None and ancien is not None:
                    d[c] = ancien[c]
        vals = [d.get(c) for c in cols]
        if iid:
            self.db.execute(f"UPDATE installations SET {', '.join(c + '=?' for c in cols)} WHERE id=?", vals + [iid])
        else:
            cur = self.db.execute(f"INSERT INTO installations({', '.join(cols)}) VALUES({', '.join('?' * len(cols))})", vals)
            iid = cur.lastrowid
        self.db.commit()
        return iid

    def supprimer(self, iid: int) -> None:
        self.db.execute("DELETE FROM installations WHERE id=?", (iid,))
        self.db.commit()

    def depuis_projet(self, params: dict, date_mes: Optional[str] = None) -> int:
        return self.enregistrer({
            "client": params.get("client", ""), "adresse": params.get("adresse", ""), "commune": params.get("commune", ""),
            "filiere": params.get("filiere", ""), "eh": params.get("eh", 0),
            "date_mes": date_mes or dt.date.today().isoformat(), "reference": params.get("reference", ""),
            "notes": "", "projet_json": json.dumps(params, ensure_ascii=False),
            "lat": params.get("lat") or None, "lon": params.get("lon") or None})

    def localiser(self, iid: int, lat: float, lon: float) -> None:
        self.db.execute("UPDATE installations SET lat=?, lon=? WHERE id=?", (lat, lon, iid))
        self.db.commit()

    # --- analyses
    PARAMS_ANALYSE = ["dbo5", "dco", "mes", "ntk", "nh4", "pt", "ph"]

    def analyses(self, iid: Optional[int] = None) -> List[sqlite3.Row]:
        if iid:
            return self.db.execute("SELECT * FROM analyses WHERE installation_id=? ORDER BY date DESC", (iid,)).fetchall()
        return self.db.execute("SELECT a.*, i.client, i.commune, i.filiere FROM analyses a JOIN installations i "
                               "ON i.id=a.installation_id ORDER BY a.date DESC").fetchall()

    def ajouter_analyse(self, iid: int, d: dict) -> int:
        cols = ["date", "point", "labo", "commentaire"] + self.PARAMS_ANALYSE
        cur = self.db.execute(f"INSERT INTO analyses(installation_id, {', '.join(cols)}) VALUES(?{', ?' * len(cols)})",
                              [iid] + [d.get(c) for c in cols])
        self.db.commit()
        return cur.lastrowid

    def supprimer_analyse(self, aid: int) -> None:
        self.db.execute("DELETE FROM analyses WHERE id=?", (aid,))
        self.db.commit()

    # --- rapports d'intervention (mode terrain)
    def ajouter_rapport(self, iid: int, date: str, typ: str, donnees: dict, dossier: str, intervention_id: Optional[int] = None) -> int:
        cur = self.db.execute("INSERT INTO rapports(installation_id, intervention_id, date, type, donnees_json, dossier) VALUES(?,?,?,?,?,?)",
                              (iid, intervention_id, date, typ, json.dumps(donnees, ensure_ascii=False), dossier))
        self.db.commit()
        return cur.lastrowid

    def rapports(self, iid: Optional[int] = None) -> List[sqlite3.Row]:
        if iid:
            return self.db.execute("SELECT * FROM rapports WHERE installation_id=? ORDER BY date DESC, id DESC", (iid,)).fetchall()
        return self.db.execute("SELECT r.*, i.client, i.commune FROM rapports r JOIN installations i ON i.id=r.installation_id "
                               "ORDER BY r.date DESC, r.id DESC").fetchall()

    def definir_pdf_rapport(self, rid: int, pdf: str) -> None:
        self.db.execute("UPDATE rapports SET pdf=? WHERE id=?", (pdf, rid))
        self.db.commit()

    # --- interventions
    def interventions(self, iid: int) -> List[sqlite3.Row]:
        return self.db.execute("SELECT * FROM interventions WHERE installation_id=? ORDER BY date DESC", (iid,)).fetchall()

    def ajouter_intervention(self, iid: int, date: str, typ: str, description: str = "", duree_h: float = 0, intervenant: str = "") -> int:
        cur = self.db.execute("INSERT INTO interventions(installation_id, date, type, description, duree_h, intervenant) VALUES(?,?,?,?,?,?)",
                              (iid, date, typ, description, duree_h, intervenant))
        self.db.commit()
        return cur.lastrowid

    def supprimer_intervention(self, xid: int) -> None:
        self.db.execute("DELETE FROM interventions WHERE id=?", (xid,))
        self.db.commit()

    # --- contrats
    def contrat(self, iid: int) -> Optional[sqlite3.Row]:
        return self.db.execute("SELECT * FROM contrats WHERE installation_id=?", (iid,)).fetchone()

    def enregistrer_contrat(self, iid: int, actif: bool, periodicite: int, prix: float, debut: str, contenu: str) -> None:
        self.db.execute("INSERT INTO contrats(installation_id, actif, periodicite_mois, prix_annuel, date_debut, contenu) "
                        "VALUES(?,?,?,?,?,?) ON CONFLICT(installation_id) DO UPDATE SET actif=excluded.actif, "
                        "periodicite_mois=excluded.periodicite_mois, prix_annuel=excluded.prix_annuel, "
                        "date_debut=excluded.date_debut, contenu=excluded.contenu",
                        (iid, int(actif), periodicite, prix, debut, contenu))
        self.db.commit()

    # --- échéances
    def _derniere(self, iid: int, types) -> Optional[dt.date]:
        q = f"SELECT MAX(date) FROM interventions WHERE installation_id=? AND type IN ({','.join('?' * len(types))})"
        return _d(self.db.execute(q, (iid, *types)).fetchone()[0])

    def echeances(self, horizon_jours: int = 120, aujourd_hui: Optional[dt.date] = None) -> List[Echeance]:
        auj = aujourd_hui or dt.date.today()
        lim = auj + dt.timedelta(days=horizon_jours)
        out: List[Echeance] = []
        for ins in self.installations():
            iid = ins["id"]
            mes = _d(ins["date_mes"])
            if not mes:
                continue
            F = FILIERES.get(ins["filiere"] or "", {})
            fam = F.get("famille", "")
            # entretien sous contrat
            c = self.contrat(iid)
            if c and c["actif"]:
                der = self._derniere(iid, ["Entretien"]) or _d(c["date_debut"]) or mes
                prochain = _ajout_mois(der, int(c["periodicite_mois"] or 12))
                if prochain <= lim:
                    out.append(Echeance(iid, ins["client"], ins["commune"], "Entretien (contrat)", prochain,
                                        f"tous les {c['periodicite_mois']} mois"))
            # faucardage annuel des filtres plantés (à faire avant le 31 décembre)
            if fam in ("phyto", "collectif"):
                der = self._derniere(iid, ["Faucardage"])
                d = dt.date(auj.year + 1, 11, 15) if der and der.year >= auj.year else dt.date(auj.year, 11, 15)
                if d <= lim:
                    out.append(Echeance(iid, ins["client"], ins["commune"], "Faucardage", d, "coupe annuelle des roseaux"))
            # curage / vidange
            ans = F.get("curage_annees")
            if ans:
                typ = "Curage" if fam in ("phyto", "collectif") else "Vidange"
                der = self._derniere(iid, [typ]) or mes
                d = _ajout_mois(der, int(ans * 12))
                if d <= lim:
                    out.append(Echeance(iid, ins["client"], ins["commune"], typ, d, f"environ tous les {ans} ans"))
        return sorted(out, key=lambda e: e.date)

    def fermer(self):
        self.db.close()


# ----------------------------------------------------------------------------- tournée d'entretien
def optimiser_tournee(depart, points):
    """Ordre de visite (plus proche voisin puis amélioration 2-opt). points = [(cle, lat, lon)].
    Renvoie (liste ordonnée, km à vol d'oiseau aller-retour)."""
    from .transport import distance_km
    if not points:
        return [], 0.0
    reste = list(points)
    ordre = []
    cur = depart
    while reste:
        j = min(range(len(reste)), key=lambda i: distance_km(cur[0], cur[1], reste[i][1], reste[i][2]))
        cur = (reste[j][1], reste[j][2])
        ordre.append(reste.pop(j))

    def d(a, b):
        return distance_km(a[0], a[1], b[0], b[1])

    def longueur(o):
        pts = [depart] + [(p[1], p[2]) for p in o] + [depart]
        return sum(d(a, b) for a, b in zip(pts, pts[1:]))

    ameliore = True
    while ameliore and len(ordre) > 3:
        ameliore = False
        for i in range(len(ordre) - 1):
            for k in range(i + 1, len(ordre)):
                nouv = ordre[:i] + ordre[i:k + 1][::-1] + ordre[k + 1:]
                if longueur(nouv) < longueur(ordre) - 1e-6:
                    ordre, ameliore = nouv, True
    return ordre, longueur(ordre)


def texte_rappel(modele: str, ech: "Echeance", ins, entreprise: str) -> str:
    F = FILIERES.get(ins["filiere"] or "", {})
    return (modele or "").format(client=ins["client"] or "", commune=ins["commune"] or "", filiere=F.get("nom", ins["filiere"] or ""),
                                 date=ech.date.strftime("%d/%m/%Y"), type=ech.type.lower(), entreprise=entreprise)

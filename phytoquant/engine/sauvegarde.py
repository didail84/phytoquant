"""Sauvegarde complète des données (prix, ouvrages, fournisseurs, réglages, filières, parc) en un fichier JSON."""
from __future__ import annotations

import datetime as dt
import json
import shutil
import sqlite3
from pathlib import Path

from .. import __version__
from . import reglages as REG

FICHIERS = ["reglages.json", "prix.json", "ouvrages.json", "fournisseurs.json", "filieres_perso.json", "catalogue_agrements.json"]
TABLES = ["installations", "interventions", "contrats", "analyses", "rapports"]


def exporter(chemin: str) -> dict:
    d = REG.dossier_utilisateur()
    out = {"application": "PhytoQuant", "type": "sauvegarde", "version": __version__,
           "date": dt.datetime.now().isoformat(timespec="seconds"), "fichiers": {}, "parc": {}}
    for f in FICHIERS:
        p = d / f
        if p.exists():
            try:
                out["fichiers"][f] = json.loads(p.read_text(encoding="utf-8"))
            except ValueError:
                pass
    db = d / "parc.sqlite"
    if db.exists():
        con = sqlite3.connect(str(db))
        con.row_factory = sqlite3.Row
        for t in TABLES:
            try:
                out["parc"][t] = [dict(r) for r in con.execute(f"SELECT * FROM {t}")]
            except sqlite3.Error:
                pass
        con.close()
    Path(chemin).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def importer(chemin: str) -> str:
    d = json.loads(Path(chemin).read_text(encoding="utf-8"))
    if d.get("type") != "sauvegarde":
        raise ValueError("Ce fichier n'est pas une sauvegarde PhytoQuant.")
    dossier = REG.dossier_utilisateur()
    sauvegarde_auto(force=True)
    for f, contenu in d.get("fichiers", {}).items():
        if f in FICHIERS:
            (dossier / f).write_text(json.dumps(contenu, ensure_ascii=False, indent=1), encoding="utf-8")
    n = 0
    if d.get("parc"):
        from .parc import Parc
        p = Parc(dossier / "parc.sqlite")
        con = p.db
        for t in reversed(TABLES):
            con.execute(f"DELETE FROM {t}")
        for t in TABLES:
            for row in d["parc"].get(t, []):
                cols = [c for c in row if c in p.colonnes(t)]
                con.execute(f"INSERT INTO {t}({','.join(cols)}) VALUES({','.join('?' * len(cols))})", [row[c] for c in cols])
                n += t == "installations"
        con.commit()
        p.fermer()
    return f"Sauvegarde du {d.get('date', '?')[:10]} restaurée ({n} installations)."


def sauvegarde_auto(force: bool = False, garder: int = 10) -> Path | None:
    """Une copie par jour dans le dossier « sauvegardes » ; les plus anciennes sont supprimées."""
    dossier = REG.dossier_utilisateur() / "sauvegardes"
    dossier.mkdir(exist_ok=True)
    f = dossier / f"sauvegarde_{dt.date.today().isoformat()}.json"
    if f.exists() and not force:
        return None
    exporter(str(f))
    for vieux in sorted(dossier.glob("sauvegarde_*.json"))[:-garder]:
        try:
            vieux.unlink()
        except OSError:
            pass
    return f

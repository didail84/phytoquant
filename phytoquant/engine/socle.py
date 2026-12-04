"""Socle commun des logiciels de Didier — partie Python (équivalent du socle 2.0 JavaScript).

- export_lot : le chiffrage au format d'échange « didail-lot », que Roseau Gestion importe
  (Devis › Importer des métrés) avec les quantités, les prix d'achat et les heures ;
- base commune : clients et chantiers partagés avec les autres logiciels
  (fichier Documents/Didail/base-commune.json, même format que le socle JavaScript) ;
- plantages : toute erreur non prévue est notée (plantages.json dans le dossier des données)
  avec un lien GitHub pré-rempli pour la signaler.
Ce module n'a besoin d'aucune bibliothèque en plus de Python.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import traceback
import unicodedata
import urllib.parse
import uuid
from pathlib import Path
from typing import Callable, Optional

DEPOT = "didail84/phytoquant"
TYPES = ["client", "chantier", "personne", "lieu", "fournisseur", "materiel"]


def _maintenant() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def norm(s: str) -> str:
    """minuscules, sans accents ni ponctuation (comme Socle.u.norm)"""
    s = unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return " ".join("".join(c if c.isalnum() else " " for c in s).split())


# ----------------------------------------------------------------------------- lot « didail-lot »
def lot_depuis_chiffrage(ch, r=None, titre: str = "", source: str = "PhytoQuant") -> dict:
    """Construit le lot d'échange à partir d'un Chiffrage (lignes groupées par lot)."""
    lots: dict = {}
    for l in ch.lignes:
        q = float(l.quantite or 0)
        if q <= 0 and not l.designation:
            continue
        des = l.designation + (f" — {l.specification}" if getattr(l, "specification", "") else "")
        lots.setdefault(l.lot or "Divers", []).append({
            "code": l.code or "", "designation": des.strip(), "unite": l.unite or "u",
            "qte": round(q, 3), "achat": round(float(l.prix_achat or 0), 4),
            "heures": round(float(l.heures or 0) / q, 4) if q else 0,
            "fournisseur": l.fournisseur or "",
        })
    for loc in getattr(ch, "locations", []) or []:
        if loc.jours and loc.prix_jour:
            lots.setdefault("Location de matériel", []).append({
                "designation": loc.nom, "unite": "j", "qte": round(float(loc.jours), 2), "achat": round(float(loc.prix_jour), 2), "heures": 0})
    p = getattr(r, "p", None)
    ref = titre or " ".join(x for x in [getattr(p, "reference", ""), getattr(p, "client", ""), getattr(p, "commune", "")] if x) or "Phyto-épuration"
    return {
        "format": "didail-lot", "version": 1, "source": source, "date": _maintenant(), "titre": ref,
        "chantier": {"client": getattr(p, "client", ""), "commune": getattr(p, "commune", ""), "adresse": getattr(p, "adresse", ""), "reference": getattr(p, "reference", "")},
        "lots": [{"titre": k, "lignes": v} for k, v in lots.items()],
    }


def export_lot(ch, r, chemin: str, titre: str = "") -> dict:
    doc = lot_depuis_chiffrage(ch, r, titre)
    Path(chemin).write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    return doc


# ----------------------------------------------------------------------------- base commune
def dossier_didail() -> Path:
    if os.environ.get("DIDAIL_DOSSIER"):
        return Path(os.environ["DIDAIL_DOSSIER"])
    docs = Path.home() / "Documents"
    return (docs if docs.exists() else Path.home()) / "Didail"


def lire_base() -> dict:
    f = dossier_didail() / "base-commune.json"
    try:
        b = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        b = {"version": 1}
    for t in TYPES:
        b.setdefault(t, [])
    return b


def ecrire_base(b: dict) -> None:
    d = dossier_didail()
    d.mkdir(parents=True, exist_ok=True)
    b["maj"] = _maintenant()
    tmp = d / "base-commune.json.tmp"
    tmp.write_text(json.dumps(b, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, d / "base-commune.json")


def enregistrer(type_: str, objet: dict) -> dict:
    """Ajoute un client, un chantier… à la base commune s'il n'y est pas déjà (même nom)."""
    if type_ not in TYPES:
        raise ValueError("type inconnu : " + type_)
    if not objet.get("nom"):
        raise ValueError("nom obligatoire")
    b = lire_base()
    for x in b[type_]:
        if norm(x.get("nom")) == norm(objet["nom"]):
            for k, v in objet.items():
                if v not in (None, "") and not x.get(k):
                    x[k] = v
            ecrire_base(b)
            return x
    o = {"id": uuid.uuid4().hex[:12], **objet, "cree": _maintenant(), "par": "PhytoQuant"}
    b[type_].append(o)
    ecrire_base(b)
    return o


def partager_projet(p) -> None:
    """Client et chantier du projet ouvert → base commune (sans rien écraser)."""
    if getattr(p, "client", ""):
        enregistrer("client", {"nom": p.client, "ville": getattr(p, "commune", ""), "source": "PhytoQuant"})
    nom = " ".join(x for x in [getattr(p, "reference", ""), getattr(p, "client", ""), getattr(p, "commune", "")] if x)
    if nom:
        enregistrer("chantier", {"nom": nom, "adresse": " ".join(x for x in [getattr(p, "adresse", ""), getattr(p, "commune", "")] if x),
                                 "client": getattr(p, "client", ""), "source": "PhytoQuant"})


# ----------------------------------------------------------------------------- plantages
def fichier_plantages(dossier: Path) -> Path:
    return Path(dossier) / "plantages.json"


def noter_plantage(dossier: Path, exc: BaseException, version: str, ou: str = "") -> dict:
    f = fichier_plantages(dossier)
    try:
        liste = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        liste = []
    pile = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))[-1500:]
    e = {"quand": _maintenant(), "ou": ou, "message": f"{type(exc).__name__}: {exc}", "pile": pile, "logiciel": "PhytoQuant", "version": version}
    if liste and liste[0].get("message") == e["message"]:
        liste[0]["fois"] = liste[0].get("fois", 1) + 1
        liste[0]["quand"] = e["quand"]
    else:
        liste.insert(0, e)
    del liste[50:]
    try:
        Path(dossier).mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(liste, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        pass
    return e


def lien_github(e: dict) -> str:
    titre = "[Plantage] " + e["message"][:80]
    corps = f"Logiciel : PhytoQuant {e['version']}\nQuand : {e['quand']}\n\n```\n{e['pile']}\n```\n\nCe que je faisais : "
    return f"https://github.com/{DEPOT}/issues/new?" + urllib.parse.urlencode({"title": titre, "body": corps, "labels": "plantage"})


def installer_plantages(dossier: Path, version: str, prevenir: Optional[Callable[[dict], None]] = None) -> None:
    """Remplace sys.excepthook : l'erreur est notée, l'utilisateur est prévenu, le logiciel continue."""
    ancien = sys.excepthook

    def crochet(t, v, tb):
        if issubclass(t, KeyboardInterrupt):
            return ancien(t, v, tb)
        v.__traceback__ = tb
        e = noter_plantage(dossier, v, version)
        try:
            if prevenir:
                prevenir(e)
        except Exception:  # noqa: BLE001 — prévenir ne doit jamais faire planter
            pass
        ancien(t, v, tb)

    sys.excepthook = crochet

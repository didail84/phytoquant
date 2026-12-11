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

LOGICIEL = "PhytoQuant"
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


# ----------------------------------------------------------------------------- Carrefour (socle 3.0)
def _nom_sur(s: str) -> str:
    s = unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode()
    return "".join(c if (c.isalnum() or c in "._-") else "_" for c in s)[:80] or "logiciel"


def _modifier_commun(nom: str, defaut: dict, fn) -> dict:
    f = dossier_didail() / nom
    try:
        v = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        v = json.loads(json.dumps(defaut))
    v = fn(v) or v
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(v, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(f)
    return v


def inscrire(version: str, suite: str = "chantier", couleur: str = "#1F7A52") -> dict:
    """Inscrit le logiciel dans le registre du Carrefour (Documents/Didail/logiciels.json) pour que
    les autres logiciels puissent l'ouvrir (Ctrl+Maj+K)."""
    gele = getattr(sys, "frozen", False)
    chemin = sys.executable
    if gele and sys.platform == "darwin" and ".app/" in chemin:
        chemin = chemin.split(".app/")[0] + ".app"
    entree = {"nom": LOGICIEL, "version": version, "socle": "3.0.0", "suite": suite, "couleur": couleur, "depot": DEPOT,
              "vu": _maintenant(), "chemin": chemin, "systeme": sys.platform}
    if not gele:
        entree.update({"python": True, "args": [os.path.abspath(sys.argv[0])] if sys.argv and sys.argv[0] else []})

    def maj(r):
        r.setdefault("logiciels", {})
        r["logiciels"][LOGICIEL] = {**r["logiciels"].get(LOGICIEL, {}), **entree}
        return r
    return _modifier_commun("logiciels.json", {"logiciels": {}}, maj)


def noter_activite(titre: str, chantier: str = "", type_: str = "action") -> None:
    a = {"quand": _maintenant(), "logiciel": LOGICIEL, "type": type_, "titre": titre}
    if chantier:
        a["chantier"] = chantier

    def maj(r):
        l = [x for x in r.get("activite", []) if not (x.get("logiciel") == LOGICIEL and x.get("titre") == titre and x.get("chantier") == a.get("chantier"))]
        r["activite"] = ([a] + l)[:300]
        return r
    _modifier_commun("activite.json", {"activite": []}, maj)


def deposer(dest: str, contenu: dict) -> Path:
    """Envoi vers un autre logiciel : il le trouve dans sa boîte (Documents/Didail/Boite/<logiciel>)
    au démarrage ou dans les 20 secondes s'il est ouvert."""
    c = {"id": uuid.uuid4().hex[:12], "quand": _maintenant(), "de": LOGICIEL, "pour": dest, **contenu}
    d = dossier_didail() / "Boite" / _nom_sur(dest)
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"envoi-{int(dt.datetime.now().timestamp() * 1000)}-{c['id']}.json"
    f.write_text(json.dumps(c, ensure_ascii=False), encoding="utf-8")
    try:
        noter_activite(f"Envoyé vers {dest} : {c.get('titre', '')}".strip(), c.get("chantier", ""), "envoi")
    except OSError:
        pass
    return f


def ouvrir_logiciel(nom: str) -> bool:
    """Ouvre un autre logiciel inscrit dans le registre."""
    import subprocess
    try:
        r = json.loads((dossier_didail() / "logiciels.json").read_text(encoding="utf-8"))
        x = r["logiciels"][nom]
    except (OSError, ValueError, KeyError):
        return False
    c = x.get("chemin", "")
    if not c or not os.path.exists(c):
        return False
    try:
        if x.get("python"):
            subprocess.Popen([c] + list(x.get("args", [])), start_new_session=True)
        elif sys.platform == "darwin" and c.endswith(".app"):
            subprocess.Popen(["open", "-a", c])
        else:
            subprocess.Popen([c] + ([x["appli"]] if x.get("appli") else []), start_new_session=True)
        return True
    except OSError:
        return False

# Mention de propriété (socle 3.2.0) — affichée en bas de la fenêtre et dans « À propos ».
MENTION = "© DIDIER BELTRAN — Toute reproduction et modification du logiciel est interdite."

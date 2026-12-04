"""Réglages de l'entreprise, bibliothèque de prix et dossier de données utilisateur."""
from __future__ import annotations

import copy
import json
import os
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"


def dossier_utilisateur() -> Path:
    """Dossier où PhytoQuant garde vos prix, réglages et le parc des installations."""
    env = os.environ.get("PHYTOQUANT_DATA")
    if env:
        d = Path(env)
    elif sys.platform == "darwin":
        d = Path.home() / "Library" / "Application Support" / "PhytoQuant"
    elif sys.platform.startswith("win"):
        d = Path(os.environ.get("APPDATA", Path.home())) / "PhytoQuant"
    else:
        d = Path.home() / ".local" / "share" / "PhytoQuant"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _lire(nom_utilisateur: str, nom_defaut: str) -> dict:
    f = dossier_utilisateur() / nom_utilisateur
    if f.exists():
        try:
            with open(f, encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, ValueError):
            pass
    with open(DATA / nom_defaut, encoding="utf-8") as fh:
        return json.load(fh)


def _ecrire(nom: str, d: dict) -> None:
    f = dossier_utilisateur() / nom
    tmp = f.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(d, fh, ensure_ascii=False, indent=1)
    tmp.replace(f)


def _fusion(defaut: dict, perso: dict) -> dict:
    """Garde les clés ajoutées dans une nouvelle version sans écraser vos valeurs."""
    out = copy.deepcopy(defaut)
    for k, v in perso.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _fusion(out[k], v)
        else:
            out[k] = v
    return out


def charger_reglages() -> dict:
    with open(DATA / "reglages_defaut.json", encoding="utf-8") as fh:
        defaut = json.load(fh)
    return _fusion(defaut, _lire("reglages.json", "reglages_defaut.json"))


def enregistrer_reglages(r: dict) -> None:
    _ecrire("reglages.json", r)


def prix_exemple() -> list:
    with open(DATA / "prix_defaut.json", encoding="utf-8") as fh:
        return json.load(fh)["articles"]


def charger_prix() -> list:
    d = _lire("prix.json", "prix_defaut.json")
    arts = d.get("articles", [])
    # ajoute les articles nouveaux d'une mise à jour sans toucher aux vôtres
    connus = {a["code"] for a in arts}
    for a in prix_exemple():
        if a["code"] not in connus:
            arts.append(a)
    return arts


def enregistrer_prix(articles: list) -> None:
    _ecrire("prix.json", {"articles": articles})


# ----------------------------------------------------------------------------- autres bibliothèques
def _lire_simple(nom: str, defaut):
    f = dossier_utilisateur() / nom
    if f.exists():
        try:
            with open(f, encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, ValueError):
            pass
    return copy.deepcopy(defaut)


def charger_filieres_perso() -> dict:
    return _lire_simple("filieres_perso.json", {})


def enregistrer_filieres_perso(d: dict) -> None:
    _ecrire("filieres_perso.json", d)


def charger_ouvrages() -> list:
    d = _lire_simple("ouvrages.json", None)
    if d is None:
        with open(DATA / "ouvrages_defaut.json", encoding="utf-8") as fh:
            d = json.load(fh)
    return d.get("ouvrages", []) if isinstance(d, dict) else d


def enregistrer_ouvrages(ouvrages: list) -> None:
    _ecrire("ouvrages.json", {"ouvrages": ouvrages})


def charger_fournisseurs() -> dict:
    """{"fournisseurs": [...], "offres": [...]}"""
    d = _lire_simple("fournisseurs.json", None)
    if d is None:
        with open(DATA / "fournisseurs_defaut.json", encoding="utf-8") as fh:
            d = json.load(fh)
    d.setdefault("fournisseurs", [])
    d.setdefault("offres", [])
    return d


def enregistrer_fournisseurs(d: dict) -> None:
    _ecrire("fournisseurs.json", d)


def charger_catalogue_agrements() -> list:
    return _lire_simple("catalogue_agrements.json", [])


def enregistrer_catalogue_agrements(lst: list) -> None:
    _ecrire("catalogue_agrements.json", lst)

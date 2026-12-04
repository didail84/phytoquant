"""Assistant IA Gemini (clé gratuite à coller dans Réglages). Tout résultat est une estimation à vérifier."""
from __future__ import annotations

import base64
import json
import re
import urllib.error
import urllib.request
from typing import Optional

MODELE_SECOURS = "gemini-flash-latest"
LIEN_CLE = "https://aistudio.google.com/app/apikey"


class ErreurIA(Exception):
    pass


def _appel(cle: str, modele: str, parts: list, json_attendu: bool, timeout: float = 90) -> str:
    if not cle:
        raise ErreurIA("Aucune clé Gemini : collez-la dans Réglages › Intelligence artificielle.")
    corps = {"contents": [{"role": "user", "parts": parts}],
             "generationConfig": {"temperature": 0.2}}
    if json_attendu:
        corps["generationConfig"]["responseMimeType"] = "application/json"
    dernier = None
    for m in [modele or MODELE_SECOURS] + ([MODELE_SECOURS] if modele != MODELE_SECOURS else []):
        req = urllib.request.Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
            data=json.dumps(corps).encode("utf-8"),
            headers={"Content-Type": "application/json", "x-goog-api-key": cle})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as rep:
                d = json.loads(rep.read())
            parts_rep = d["candidates"][0]["content"]["parts"]
            return "".join(p.get("text", "") for p in parts_rep)
        except urllib.error.HTTPError as e:
            dernier = e
            if e.code in (404, 400) and m != MODELE_SECOURS:
                continue
            if e.code in (401, 403):
                raise ErreurIA("Clé Gemini refusée : vérifiez-la dans Réglages.") from e
            if e.code == 429:
                raise ErreurIA("Quota Gemini atteint : réessayez dans quelques minutes.") from e
            raise ErreurIA(f"Gemini a répondu par une erreur {e.code}.") from e
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise ErreurIA("Gemini injoignable : vérifiez la connexion Internet.") from e
        except (KeyError, IndexError, ValueError) as e:
            raise ErreurIA("Réponse de Gemini illisible (contenu bloqué ou vide).") from e
    raise ErreurIA(f"Modèle Gemini indisponible ({dernier}). Changez le modèle dans Réglages.")


def _json(txt: str) -> dict:
    txt = txt.strip()
    m = re.search(r"\{.*\}", txt, re.S)
    try:
        return json.loads(m.group(0) if m else txt)
    except ValueError as e:
        raise ErreurIA("Gemini n'a pas renvoyé de données exploitables.") from e


PROMPT_PLAN = """Tu analyses un plan de masse ou un plan de géomètre d'une maison individuelle en France, pour implanter un assainissement.
L'image fait {w} × {h} pixels. Origine (0,0) en haut à gauche, x vers la droite, y vers le bas.
Repère et renvoie UNIQUEMENT un JSON :
{{
 "echelle": {{"x1": px, "y1": px, "x2": px, "y2": px, "distance_m": nombre}} ou null,   // deux points d'une cote lisible ou d'une échelle graphique, et la distance réelle indiquée
 "maison": {{"x": px, "y": px, "w": px, "h": px}} ou null,                              // rectangle englobant l'habitation principale
 "limites": [[[x,y],[x,y],...]],                                                          // contour(s) de la parcelle ou limites de propriété
 "arbres": [[x,y], ...],
 "puits": [[x,y], ...],                                                                   // puits, forages, captages d'eau
 "commentaire": "phrase courte en français sur ce que tu as reconnu et tes doutes"
}}
Ne devine pas : laisse null ou une liste vide si tu n'es pas sûr."""


def lire_plan(cle: str, modele: str, image_png: bytes, w: int, h: int) -> dict:
    parts = [{"text": PROMPT_PLAN.format(w=w, h=h)},
             {"inline_data": {"mime_type": "image/png", "data": base64.b64encode(image_png).decode("ascii")}}]
    return _json(_appel(cle, modele, parts, True))


def rediger(cle: str, modele: str, consigne: str, donnees: str) -> str:
    parts = [{"text": consigne + "\n\nDonnées du projet :\n" + donnees +
              "\n\nRéponds en français, sans markdown, en paragraphes courts et concrets. N'invente aucun chiffre absent des données."}]
    return _appel(cle, modele, parts, False).strip()


def question(cle: str, modele: str, q: str, contexte: str) -> str:
    parts = [{"text": "Tu aides un chef de chantier en assainissement (phyto-épuration, filières ANC, DTU 64.1). "
                      "Réponds en français, brièvement, à partir des données fournies ; dis clairement ce qui est une estimation.\n\n"
                      f"Données du projet :\n{contexte}\n\nQuestion : {q}"}]
    return _appel(cle, modele, parts, False).strip()

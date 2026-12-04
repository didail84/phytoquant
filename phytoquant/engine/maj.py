"""Vérification des mises à jour sur GitHub (compatible avec Relais)."""
from __future__ import annotations

import json
import re
import urllib.request
from typing import Optional, Tuple

from .. import __version__


def _tuple(v: str) -> Tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", v or "")[:3]) or (0,)


def verifier(depot: str, version: str = __version__, timeout: float = 8) -> Optional[dict]:
    """Renvoie {"version", "url", "notes"} si une version plus récente existe, sinon None (silencieux hors ligne)."""
    if not depot:
        return None
    req = urllib.request.Request(f"https://api.github.com/repos/{depot}/releases/latest",
                                 headers={"User-Agent": "PhytoQuant", "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as rep:
            d = json.loads(rep.read())
    except Exception:
        return None
    tag = d.get("tag_name", "")
    if _tuple(tag) > _tuple(version):
        return {"version": tag.lstrip("v"), "url": d.get("html_url", f"https://github.com/{depot}/releases"),
                "notes": (d.get("body") or "")[:1500]}
    return None

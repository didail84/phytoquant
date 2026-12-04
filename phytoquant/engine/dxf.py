"""Échanges DXF avec le bureau d'études : export du plan (DXF R12, mètres) et lecture d'un DXF comme fond de plan."""
from __future__ import annotations

import math
from typing import Dict, List, Tuple

from .calcul import Resultat, rect_unite, rect_maison, fr

COULEURS = {"MAISON": 7, "OUVRAGES": 3, "LITS": 82, "EPANDAGE": 5, "LIMITES": 1, "ARBRES": 94,
            "CAPTAGES": 4, "RESEAUX": 150, "TEXTES": 7}


class _Dxf:
    def __init__(self):
        self.e: List[str] = []

    def _g(self, *paires):
        for code, val in paires:
            self.e.append(f"{code}\n{val}")

    def ligne(self, calque, x1, y1, x2, y2):
        self._g((0, "LINE"), (8, calque), (10, f"{x1:.3f}"), (20, f"{-y1:.3f}"), (30, 0), (11, f"{x2:.3f}"), (21, f"{-y2:.3f}"), (31, 0))

    def rect(self, calque, x, y, w, h):
        pts = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
        for a, b in zip(pts, pts[1:] + pts[:1]):
            self.ligne(calque, *a, *b)

    def poly(self, calque, pts, fermee=False):
        seq = list(zip(pts, pts[1:])) + ([(pts[-1], pts[0])] if fermee and len(pts) > 2 else [])
        for a, b in seq:
            self.ligne(calque, a[0], a[1], b[0], b[1])

    def cercle(self, calque, x, y, r):
        self._g((0, "CIRCLE"), (8, calque), (10, f"{x:.3f}"), (20, f"{-y:.3f}"), (30, 0), (40, f"{r:.3f}"))

    def texte(self, calque, x, y, h, txt):
        txt = txt.replace("\n", " ")
        self._g((0, "TEXT"), (8, calque), (10, f"{x:.3f}"), (20, f"{-y:.3f}"), (30, 0), (40, f"{h:.3f}"), (1, txt))

    def contenu(self) -> str:
        tete = ["0", "SECTION", "2", "HEADER", "9", "$ACADVER", "1", "AC1009", "0", "ENDSEC",
                "0", "SECTION", "2", "TABLES", "0", "TABLE", "2", "LAYER", "70", str(len(COULEURS))]
        for nom, col in COULEURS.items():
            tete += ["0", "LAYER", "2", nom, "70", "0", "62", str(col), "6", "CONTINUOUS"]
        tete += ["0", "ENDTAB", "0", "ENDSEC", "0", "SECTION", "2", "ENTITIES"]
        return "\n".join(tete + self.e + ["0", "ENDSEC", "0", "EOF"]) + "\n"


def exporter_dxf(r: Resultat, chemin: str) -> None:
    d = _Dxf()
    plan = r.p.plan or {}
    m = rect_maison(r)
    if m:
        d.rect("MAISON", *m)
        d.texte("TEXTES", m[0] + 0.5, m[1] + m[3] / 2, 0.6, "Habitation")
    rects = {"maison": m}
    for u in r.unites:
        rc = rect_unite(r, u)
        if not rc:
            continue
        rects[u.code] = rc
        x, y, w, h = rc
        rot = bool(plan.get("objets", {}).get(u.code, {}).get("rot"))
        calque = "EPANDAGE" if u.kind == "tranchees" else "OUVRAGES"
        d.rect(calque, x, y, w, h)
        if u.kind == "filtre":
            for i in range(u.lits):
                if not rot:
                    d.rect("LITS", x + u.t + i * (u.w_lit + u.t), y + u.t, u.w_lit, u.L_lit)
                else:
                    d.rect("LITS", x + u.t, y + u.t + i * (u.w_lit + u.t), u.L_lit, u.w_lit)
        elif u.kind == "tranchees":
            n, l, entr, ew = u.tranchees
            for i in range(n):
                if not rot:
                    d.rect("EPANDAGE", x + 1.0, y + i * entr, l, ew)
                else:
                    d.rect("EPANDAGE", x + i * entr, y + 1.0, ew, l)
        d.texte("TEXTES", x, y - 0.4, 0.4, f"{u.nom} {fr(u.surface, 1) + ' m2' if u.surface else ''}")
    for lim in plan.get("limites", []):
        if len(lim) >= 2:
            d.poly("LIMITES", [tuple(p) for p in lim], fermee=bool(plan.get("limites_fermees")))
    for a in plan.get("arbres", []):
        d.cercle("ARBRES", a[0], a[1], 1.2)
    for c in plan.get("captages", []):
        d.cercle("CAPTAGES", c[0], c[1], 0.5)
        d.cercle("CAPTAGES", c[0], c[1], 35.0)
    if plan.get("rejet"):
        x, y = plan["rejet"]
        d.cercle("RESEAUX", x, y, 0.4)
        d.texte("TEXTES", x + 0.6, y, 0.4, "Rejet")
    chaine = list(r.longueurs.items())
    for cle, L in chaine:
        a, b = cle.split(">")
        ra, rb = rects.get(a), rects.get(b)
        if ra and rb:
            pa = (ra[0] + ra[2] / 2, ra[1] + ra[3] / 2)
            pb = (rb[0] + rb[2] / 2, rb[1] + rb[3] / 2)
            d.ligne("RESEAUX", *pa, *pb)
            d.texte("TEXTES", (pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2, 0.3, f"{fr(L, 1)} m")
    with open(chemin, "w", encoding="ascii", errors="replace") as f:
        f.write(d.contenu())


def lire_dxf(chemin: str, unite_m: float = 0.0) -> Tuple[List[Tuple], Tuple[float, float, float, float], float]:
    """Lit un DXF et renvoie (primitives en mètres, emprise (xmin, ymin, xmax, ymax), facteur unité).

    Primitives : ("L", x1, y1, x2, y2) | ("C", x, y, r) | ("A", x, y, r, a1, a2) | ("T", x, y, h, texte).
    Les y sont inversés (vers le bas) comme sur le plan.
    """
    import ezdxf
    doc = ezdxf.readfile(chemin)
    if not unite_m:
        ins = doc.header.get("$INSUNITS", 6)
        unite_m = {1: 0.0254, 2: 0.3048, 4: 0.001, 5: 0.01, 6: 1.0}.get(ins, 1.0)
    k = unite_m
    prims: List[Tuple] = []

    def ajoute_pts(pts, fermee=False):
        pts = [(p[0] * k, -p[1] * k) for p in pts]
        seq = list(zip(pts, pts[1:])) + ([(pts[-1], pts[0])] if fermee and len(pts) > 2 else [])
        for a, b in seq:
            prims.append(("L", a[0], a[1], b[0], b[1]))

    msp = doc.modelspace()
    for e in msp:
        t = e.dxftype()
        try:
            if t == "LINE":
                ajoute_pts([e.dxf.start, e.dxf.end])
            elif t == "LWPOLYLINE":
                ajoute_pts([(p[0], p[1]) for p in e.get_points("xy")], e.closed)
            elif t == "POLYLINE":
                ajoute_pts([(v.dxf.location[0], v.dxf.location[1]) for v in e.vertices], e.is_closed)
            elif t == "CIRCLE":
                prims.append(("C", e.dxf.center[0] * k, -e.dxf.center[1] * k, e.dxf.radius * k))
            elif t == "ARC":
                prims.append(("A", e.dxf.center[0] * k, -e.dxf.center[1] * k, e.dxf.radius * k, e.dxf.start_angle, e.dxf.end_angle))
            elif t in ("TEXT", "MTEXT"):
                txt = e.dxf.text if t == "TEXT" else e.plain_text()
                h = (e.dxf.height if t == "TEXT" else e.dxf.char_height) * k
                p = e.dxf.insert
                prims.append(("T", p[0] * k, -p[1] * k, h, txt))
        except (AttributeError, ValueError, TypeError):
            continue
    if not prims:
        raise ValueError("Aucun élément lisible dans ce DXF (lignes, polylignes, cercles, textes).")
    xs, ys = [], []
    for p in prims:
        if p[0] == "L":
            xs += [p[1], p[3]]
            ys += [p[2], p[4]]
        elif p[0] in ("C", "A"):
            xs += [p[1] - p[3], p[1] + p[3]]
            ys += [p[2] - p[3], p[2] + p[3]]
        else:
            xs.append(p[1])
            ys.append(p[2])
    return prims, (min(xs), min(ys), max(xs), max(ys)), k

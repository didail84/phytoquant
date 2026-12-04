"""Petite géométrie plane (mètres) pour le plan de positionnement."""
from __future__ import annotations

import math
from typing import Iterable, Sequence, Tuple

Rect = Tuple[float, float, float, float]   # x, y, largeur, hauteur
Pt = Tuple[float, float]


def dist_pt_pt(a: Pt, b: Pt) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def dist_rect_pt(r: Rect, p: Pt) -> float:
    x, y, w, h = r
    dx = max(x - p[0], 0.0, p[0] - (x + w))
    dy = max(y - p[1], 0.0, p[1] - (y + h))
    return math.hypot(dx, dy)


def dist_rect_rect(a: Rect, b: Rect) -> float:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    dx = max(bx - (ax + aw), ax - (bx + bw), 0.0)
    dy = max(by - (ay + ah), ay - (by + bh), 0.0)
    return math.hypot(dx, dy)


def _seg_seg(p1: Pt, p2: Pt, p3: Pt, p4: Pt) -> float:
    def croise(a, b, c, d):
        def o(p, q, r):
            return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
        d1, d2, d3, d4 = o(c, d, a), o(c, d, b), o(a, b, c), o(a, b, d)
        return (d1 * d2 < 0) and (d3 * d4 < 0)
    if croise(p1, p2, p3, p4):
        return 0.0
    return min(dist_pt_seg(p1, p3, p4), dist_pt_seg(p2, p3, p4), dist_pt_seg(p3, p1, p2), dist_pt_seg(p4, p1, p2))


def dist_pt_seg(p: Pt, a: Pt, b: Pt) -> float:
    vx, vy = b[0] - a[0], b[1] - a[1]
    l2 = vx * vx + vy * vy
    if l2 == 0:
        return dist_pt_pt(p, a)
    t = max(0.0, min(1.0, ((p[0] - a[0]) * vx + (p[1] - a[1]) * vy) / l2))
    return dist_pt_pt(p, (a[0] + t * vx, a[1] + t * vy))


def dist_rect_polyligne(r: Rect, pts: Sequence[Pt]) -> float:
    if not pts:
        return math.inf
    if len(pts) == 1:
        return dist_rect_pt(r, pts[0])
    x, y, w, h = r
    coins = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    cotes = list(zip(coins, coins[1:] + coins[:1]))
    best = math.inf
    for a, b in zip(pts, pts[1:]):
        if dist_rect_pt(r, a) == 0 or dist_rect_pt(r, b) == 0:
            return 0.0
        for c, d in cotes:
            best = min(best, _seg_seg(a, b, c, d))
    return best


def longueur_polyligne(pts: Iterable[Pt]) -> float:
    pts = list(pts)
    return sum(dist_pt_pt(a, b) for a, b in zip(pts, pts[1:]))

"""Vue 3D de l'installation (dessin logiciel, sans carte graphique 3D) : maison, filtres en gabions, épandage, arbres."""
from __future__ import annotations

import math
from typing import List, Optional, Tuple

from PySide6.QtCore import Qt, QPointF, QRectF, Signal
from PySide6.QtGui import QPainter, QColor, QPen, QBrush, QPolygonF, QImage, QFont, QLinearGradient
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QFileDialog

from ..engine.calcul import Resultat, rect_unite, rect_maison, fr
from .style import C

V3 = Tuple[float, float, float]


class Scene3D(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(300)
        self.az = math.radians(35)
        self.el = math.radians(35)
        self.zoom = 1.0
        self.faces: List[Tuple[List[V3], QColor, Optional[QColor]]] = []
        self.lignes: List[Tuple[List[V3], QColor, float, bool]] = []
        self.boules: List[Tuple[V3, float, QColor]] = []
        self.textes: List[Tuple[V3, str]] = []
        self.centre = (0.0, 0.0, 0.0)
        self.taille = 30.0
        self._souris = None
        self.setMouseTracking(False)

    # ------------------------------------------------------------ construction
    def vider(self):
        self.faces, self.lignes, self.boules, self.textes = [], [], [], []

    def boite(self, x, y, w, l, z0, z1, couleur: QColor, toit=None):
        c = couleur
        bas = [(x, y, z0), (x + w, y, z0), (x + w, y + l, z0), (x, y + l, z0)]
        haut = [(px, py, z1) for px, py, _ in bas]
        cote = c.darker(115)
        for i in range(4):
            a, b = bas[i], bas[(i + 1) % 4]
            self.faces.append(([a, b, (b[0], b[1], z1), (a[0], a[1], z1)], cote if i % 2 else c.darker(130), None))
        if toit is None:
            self.faces.append((haut, c.lighter(110), None))

    def maison(self, x, y, w, l):
        h = 2.8
        self.boite(x, y, w, l, 0, h, QColor(232, 222, 200), toit=True)
        roof = QColor(170, 80, 60)
        if w >= l:
            ym = y + l / 2
            fa = [(x, y, h), (x + w, y, h), (x + w, ym, h + 1.6), (x, ym, h + 1.6)]
            fb = [(x, y + l, h), (x + w, y + l, h), (x + w, ym, h + 1.6), (x, ym, h + 1.6)]
            self.faces += [(fa, roof, None), (fb, roof.darker(115), None),
                           ([(x, y, h), (x, y + l, h), (x, ym, h + 1.6)], QColor(232, 222, 200), None),
                           ([(x + w, y, h), (x + w, y + l, h), (x + w, ym, h + 1.6)], QColor(220, 208, 185), None)]
        else:
            xm = x + w / 2
            fa = [(x, y, h), (x, y + l, h), (xm, y + l, h + 1.6), (xm, y, h + 1.6)]
            fb = [(x + w, y, h), (x + w, y + l, h), (xm, y + l, h + 1.6), (xm, y, h + 1.6)]
            self.faces += [(fa, roof, None), (fb, roof.darker(115), None),
                           ([(x, y, h), (x + w, y, h), (xm, y, h + 1.6)], QColor(232, 222, 200), None),
                           ([(x, y + l, h), (x + w, y + l, h), (xm, y + l, h + 1.6)], QColor(220, 208, 185), None)]
        self.textes.append(((x + w / 2, y + l / 2, h + 2.2), "Habitation"))

    def dalle(self, pts2d, z, couleur, contour=None):
        self.faces.append(([(px, py, z) for px, py in pts2d], couleur, contour))

    def construire(self, r: Resultat, plan: dict):
        self.vider()
        p = r.p
        m = rect_maison(r)
        xs, ys = [], []
        if m:
            self.maison(*m)
            xs += [m[0], m[0] + m[2]]
            ys += [m[1], m[1] + m[3]]
        gab = QColor(105, 112, 108)
        for u in r.unites:
            rc = rect_unite(r, u)
            if not rc:
                continue
            x, y, w, l = rc
            xs += [x, x + w]
            ys += [y, y + l]
            rot = bool(plan.get("objets", {}).get(u.code, {}).get("rot"))
            if u.kind == "filtre":
                bloc = next((b for b in r.blocs if b.code == u.code), None)
                prof = bloc.profondeur if bloc else 0.4
                haut = max(0.15, p.g_h - prof)
                t = u.t
                surf = max(0.03, -prof + (bloc.h_substrat if bloc else 0.6))
                surf = min(surf, haut - 0.05)
                # murs de gabions
                self.boite(x, y, w, t, 0, haut, gab)
                self.boite(x, y + l - t, w, t, 0, haut, gab)
                self.boite(x, y + t, t, l - 2 * t, 0, haut, gab)
                self.boite(x + w - t, y + t, t, l - 2 * t, 0, haut, gab)
                vert = QColor(120, 165, 95) if u.code in ("FV", "E1") else QColor(150, 190, 120)
                for i in range(u.lits):
                    if not rot:
                        bx, by, bw, bl = x + t + i * (u.w_lit + t), y + t, u.w_lit, u.L_lit
                    else:
                        bx, by, bw, bl = x + t, y + t + i * (u.w_lit + t), u.L_lit, u.w_lit
                    if i > 0:
                        if not rot:
                            self.boite(bx - t, y + t, t, l - 2 * t, 0, haut, gab)
                        else:
                            self.boite(x + t, by - t, w - 2 * t, t, 0, haut, gab)
                    self.dalle([(bx, by), (bx + bw, by), (bx + bw, by + bl), (bx, by + bl)], surf, vert, QColor(80, 120, 70))
                    # roseaux
                    n = max(2, int(bw * bl))
                    pas = math.sqrt(bw * bl / n)
                    yy = by + pas / 2
                    while yy < by + bl:
                        xx = bx + pas / 2
                        while xx < bx + bw:
                            self.lignes.append(([(xx, yy, surf), (xx, yy, surf + 1.4)], QColor(95, 135, 60), 1.3, False))
                            xx += pas
                        yy += pas
                self.textes.append(((x + w / 2, y + l / 2, haut + 1.8), f"{u.nom} {fr(u.surface, 1)} m²"))
            elif u.kind == "tranchees":
                n, lg, entr, ew = u.tranchees
                for i in range(n):
                    if not rot:
                        tx, ty, tw, tl = x + 1.0, y + i * entr, lg, ew
                    else:
                        tx, ty, tw, tl = x + i * entr, y + 1.0, ew, lg
                    self.dalle([(tx, ty), (tx + tw, ty), (tx + tw, ty + tl), (tx, ty + tl)], 0.02, QColor(150, 120, 85))
                self.textes.append(((x + w / 2, y + l / 2, 0.8), f"Épandage {n} × {fr(lg, 1)} m"))
            elif u.kind == "tertre":
                sw, sl = u.sommet
                if rot:
                    sw, sl = sl, sw
                hx, hy = x + (w - sw) / 2, y + (l - sl) / 2
                H = 1.1
                base = [(x, y, 0), (x + w, y, 0), (x + w, y + l, 0), (x, y + l, 0)]
                top = [(hx, hy, H), (hx + sw, hy, H), (hx + sw, hy + sl, H), (hx, hy + sl, H)]
                talus = QColor(150, 185, 115)
                for i in range(4):
                    self.faces.append(([base[i], base[(i + 1) % 4], top[(i + 1) % 4], top[i]], talus.darker(105 + 10 * (i % 2)), None))
                self.faces.append((top, QColor(165, 200, 130), None))
                self.textes.append(((x + w / 2, y + l / 2, H + 1.2), "Tertre"))
            elif u.kind == "massif":
                self.dalle([(x, y), (x + w, y), (x + w, y + l), (x, y + l)], 0.03, QColor(200, 185, 140), QColor(140, 120, 80))
                self.textes.append(((x + w / 2, y + l / 2, 0.8), u.nom))
            else:
                self.boite(x, y, w, l, 0, 0.12, QColor(80, 95, 105))
                self.boite(x + w / 2 - 0.15, y + l / 2 - 0.15, 0.3, 0.3, 0.12, 0.6, QColor(60, 70, 80))
                self.textes.append(((x + w / 2, y + l / 2, 1.2), u.nom))
        for a in plan.get("arbres", []):
            self.boite(a[0] - 0.15, a[1] - 0.15, 0.3, 0.3, 0, 2.2, QColor(110, 80, 50))
            self.boules.append(((a[0], a[1], 3.4), 1.6, QColor(70, 130, 60)))
            xs.append(a[0])
            ys.append(a[1])
        for lim in plan.get("limites", []):
            if len(lim) >= 2:
                self.lignes.append(([(q[0], q[1], 0.05) for q in lim], QColor(160, 70, 40), 2.0, True))
        for c in plan.get("captages", []):
            self.boite(c[0] - 0.5, c[1] - 0.5, 1.0, 1.0, 0, 0.6, QColor(90, 140, 190))
            self.textes.append(((c[0], c[1], 1.4), "Captage"))
        rects = {"maison": m}
        rects.update({u.code: rect_unite(r, u) for u in r.unites})
        for cle in r.longueurs:
            a, b = cle.split(">")
            ra, rb = rects.get(a), rects.get(b)
            if ra and rb:
                self.lignes.append(([(ra[0] + ra[2] / 2, ra[1] + ra[3] / 2, 0.06), (rb[0] + rb[2] / 2, rb[1] + rb[3] / 2, 0.06)],
                                    QColor(C["eau"]), 3.0, False))
        if xs:
            self.centre = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, 0.0)
            self.taille = max(max(xs) - min(xs), max(ys) - min(ys), 10)
            self.emprise = (min(xs) - 4, min(ys) - 4, max(xs) + 4, max(ys) + 4)
        self.update()

    # ------------------------------------------------------------ projection
    def _proj(self, p: V3):
        x, y, z = p[0] - self.centre[0], p[1] - self.centre[1], p[2]
        ca, sa = math.cos(self.az), math.sin(self.az)
        xr = x * ca - y * sa
        yr = x * sa + y * ca
        ce, se = math.cos(self.el), math.sin(self.el)
        sy = yr * se - z * ce
        prof = yr * ce + z * se
        w, h = getattr(self, "_dim", None) or (self.width(), self.height())
        k = min(w, h) / (self.taille * 1.25) * self.zoom
        return QPointF(w / 2 + xr * k, h / 2 + sy * k), prof, k

    def paintEvent(self, ev):
        pt = QPainter(self)
        pt.setRenderHint(QPainter.Antialiasing)
        g = QLinearGradient(0, 0, 0, self.height())
        g.setColorAt(0, QColor(205, 225, 240))
        g.setColorAt(1, QColor(235, 242, 238))
        pt.fillRect(self.rect(), g)
        self._dim = None
        self.dessiner(pt)
        pt.end()

    def dessiner(self, pt: QPainter):
        if not hasattr(self, "emprise"):
            return
        x0, y0, x1, y1 = self.emprise
        sol = [self._proj((x0, y0, 0))[0], self._proj((x1, y0, 0))[0], self._proj((x1, y1, 0))[0], self._proj((x0, y1, 0))[0]]
        pt.setPen(QPen(QColor(150, 175, 140), 1))
        pt.setBrush(QColor(196, 216, 170))
        pt.drawPolygon(QPolygonF(sol))
        pen_grille = QPen(QColor(180, 200, 160), 1)
        pt.setPen(pen_grille)
        pas = 5
        gx = math.floor(x0 / pas) * pas
        while gx <= x1:
            pt.drawLine(self._proj((gx, y0, 0))[0], self._proj((gx, y1, 0))[0])
            gx += pas
        gy = math.floor(y0 / pas) * pas
        while gy <= y1:
            pt.drawLine(self._proj((x0, gy, 0))[0], self._proj((x1, gy, 0))[0])
            gy += pas
        elements = []
        for pts, col, contour in self.faces:
            pr = [self._proj(q) for q in pts]
            prof = sum(q[1] for q in pr) / len(pr)
            elements.append((prof, 0, [q[0] for q in pr], col, contour))
        for pts, col, ep, tir in self.lignes:
            pr = [self._proj(q) for q in pts]
            prof = max(q[1] for q in pr) + 0.01
            elements.append((prof, 1, [q[0] for q in pr], col, (ep, tir)))
        for c, ray, col in self.boules:
            q, prof, k = self._proj(c)
            elements.append((prof, 2, q, col, ray * k))
        elements.sort(key=lambda e: e[0])
        for prof, typ, geo, col, extra in elements:
            if typ == 0:
                pt.setPen(QPen(extra or col.darker(140), 0.8))
                pt.setBrush(col)
                pt.drawPolygon(QPolygonF(geo))
            elif typ == 1:
                ep, tir = extra
                pen = QPen(col, ep, Qt.DashLine if tir else Qt.SolidLine, Qt.RoundCap)
                pt.setPen(pen)
                for a, b in zip(geo, geo[1:]):
                    pt.drawLine(a, b)
            else:
                pt.setPen(QPen(col.darker(130), 1))
                pt.setBrush(col)
                pt.drawEllipse(geo, extra, extra * 0.85)
        f = QFont()
        f.setPixelSize(12)
        f.setBold(True)
        pt.setFont(f)
        for pos, txt in self.textes:
            q = self._proj(pos)[0]
            br = pt.fontMetrics().boundingRect(txt)
            box = QRectF(q.x() - br.width() / 2 - 4, q.y() - br.height() / 2 - 2, br.width() + 8, br.height() + 4)
            pt.setPen(Qt.NoPen)
            pt.setBrush(QColor(255, 255, 255, 200))
            pt.drawRoundedRect(box, 3, 3)
            pt.setPen(QColor(24, 35, 31))
            pt.drawText(box, Qt.AlignCenter, txt)

    # ------------------------------------------------------------ interaction
    def mousePressEvent(self, e):
        self._souris = e.position()

    def mouseMoveEvent(self, e):
        if self._souris is None:
            return
        d = e.position() - self._souris
        self._souris = e.position()
        self.az += d.x() * 0.01
        self.el = min(math.radians(89), max(math.radians(5), self.el + d.y() * 0.01))
        self.update()

    def mouseReleaseEvent(self, e):
        self._souris = None

    def wheelEvent(self, e):
        self.zoom *= 1.12 if e.angleDelta().y() > 0 else 1 / 1.12
        self.zoom = min(8, max(0.2, self.zoom))
        self.update()

    def vue(self, az, el):
        self.az, self.el, self.zoom = math.radians(az), math.radians(el), 1.0
        self.update()

    def image(self, largeur=1600, hauteur=1000) -> QImage:
        img = QImage(largeur, hauteur, QImage.Format_ARGB32)
        img.fill(QColor(235, 242, 238))
        self._dim = (largeur, hauteur)
        pt = QPainter(img)
        pt.setRenderHint(QPainter.Antialiasing)
        self.dessiner(pt)
        pt.end()
        self._dim = None
        return img


class Vue3D(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        bar = QHBoxLayout()
        aide = QLabel("Cliquer-glisser pour tourner, molette pour zoomer.")
        aide.setObjectName("sousTitre")
        bar.addWidget(aide, 1)
        for lib, az, el in [("Vue 3/4", 35, 35), ("Vue de dessus", 0, 89), ("Vue de face", 0, 12), ("Vue de côté", 90, 15)]:
            b = QPushButton(lib)
            b.setObjectName("secondaire")
            b.clicked.connect(lambda _=False, a=az, e=el: self.scene.vue(a, e))
            bar.addWidget(b)
        b = QPushButton("Exporter l'image…")
        b.clicked.connect(self.exporter)
        bar.addWidget(b)
        lay.addLayout(bar)
        self.scene = Scene3D()
        lay.addWidget(self.scene, 1)

    def dessiner(self, r: Resultat, plan: dict):
        self.scene.construire(r, plan or {})

    def exporter(self):
        chemin, _ = QFileDialog.getSaveFileName(self, "Exporter la vue 3D", "Vue3D.png", "Image PNG (*.png)")
        if chemin:
            self.scene.image().save(chemin if chemin.lower().endswith(".png") else chemin + ".png")

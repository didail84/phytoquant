"""Profil en long des liaisons (terrain naturel, fil d'eau, ouvrages, postes de relevage)."""
from __future__ import annotations

from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QPen, QColor, QPainter, QPainterPath, QImage, QBrush, QFont
from PySide6.QtWidgets import QGraphicsView, QGraphicsScene, QGraphicsSimpleTextItem

from ..engine.calcul import Resultat, fr
from .style import C

SX = 30.0     # px par mètre en long
SZ = 150.0    # px par mètre en hauteur (exagération ×5)


class VueProfil(QGraphicsView):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.sc = QGraphicsScene(self)
        self.setScene(self.sc)
        self.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        self.setBackgroundBrush(QColor(C["surface2"]))
        self.setDragMode(QGraphicsView.ScrollHandDrag)

    def _t(self, txt, x, y, taille=13, couleur=None, gras=False, centre=True, rot=0):
        it = QGraphicsSimpleTextItem(txt)
        f = QFont()
        f.setPixelSize(taille)
        f.setBold(gras)
        it.setFont(f)
        it.setBrush(QColor(couleur or C["encre"]))
        br = it.boundingRect()
        it.setPos(x - (br.width() / 2 if centre else 0), y - br.height() / 2)
        if rot:
            it.setTransformOriginPoint(br.width() / 2, br.height() / 2)
            it.setRotation(rot)
        self.sc.addItem(it)

    def dessiner(self, r: Resultat):
        sc = self.sc
        sc.clear()
        p = r.p
        if not r.segments:
            self._t("Aucune liaison à représenter.", 0, 0, 14)
            return
        if not p.alti:
            self._t("Activez « Vérifier l'écoulement avec les cotes » dans le panneau Altimétrie pour tracer le profil en long.",
                    0, 0, 14, C["gris"], centre=False)
            return
        zs = []
        for s in r.segments:
            zs += [s.z_depart, s.z_arrivee, s.tn_depart, s.tn_arrivee]
        zref = max(zs) + 0.5
        Y = lambda z: (zref - z) * SZ
        x = 0.0
        tn_path = QPainterPath()
        fe_pen = QPen(QColor(C["eau"]), 3, Qt.SolidLine, Qt.RoundCap)
        tn_pen = QPen(QColor("#8A6A3B"), 2)
        prem = True
        unites = {u.nom: u for u in r.unites}
        for s in r.segments:
            x0, x1 = x, x + s.longueur
            if prem:
                tn_path.moveTo(x0 * SX, Y(s.tn_depart))
                self._t(f"{s.de}\nTN {fr(s.tn_depart)}\nFE {fr(s.z_depart)}", x0 * SX, Y(s.tn_depart) - 40, 13)
                prem = False
            tn_path.lineTo(x1 * SX, Y(s.tn_arrivee))
            if s.refoulement:
                pen = QPen(QColor("#A33B2B"), 3, Qt.DashLine)
                sc.addLine(x0 * SX, Y(s.z_depart - 1.2), x0 * SX, Y(s.z_depart), QPen(QColor("#A33B2B"), 2))
                sc.addRect(QRectF(x0 * SX - 12, Y(s.z_depart - 0.1), 24, 1.2 * SZ), QPen(QColor("#A33B2B"), 1.5), QBrush(QColor(248, 225, 220)))
                sc.addLine(x0 * SX, Y(s.z_depart - 0.2), x1 * SX, Y(s.z_arrivee), pen)
                self._t(f"Poste de relevage\nHMT ≈ {fr(s.hmt, 1)} m", x0 * SX + 10, Y(s.z_depart - 1.2) + 26, 13, "#A33B2B", True, False)
            else:
                z_fin = s.z_depart - s.longueur * s.pente / 100
                sc.addLine(x0 * SX, Y(s.z_depart), x1 * SX, Y(z_fin), fe_pen)
                if abs(z_fin - s.z_arrivee) > 0.005:
                    sc.addLine(x1 * SX, Y(z_fin), x1 * SX, Y(s.z_arrivee), QPen(QColor(C["eau"]), 1.5, Qt.DotLine))
            self._t(f"{fr(s.longueur, 1)} m à {fr(s.pente, 1)} %", (x0 + x1) / 2 * SX,
                    Y((s.z_depart + s.z_arrivee) / 2) + 18, 10, C["eau"], True)
            # ouvrage d'arrivée
            u = unites.get(s.vers)
            larg = (u.w if u else 1.0)
            self._t(f"{s.vers}\nTN {fr(s.tn_arrivee)}\nentrée {fr(s.z_arrivee)}", (x1 + larg / 2) * SX, Y(s.tn_arrivee) - 44, 13, gras=True)
            if u:
                fond = s.tn_arrivee + (u.z_out if u.z_out is not None else u.z_in) - 0.1
                haut = s.tn_arrivee + max(u.z_in + 0.15, 0.0 if u.kind != "tertre" else 1.1)
                sc.addRect(QRectF(x1 * SX, Y(haut), larg * SX, (haut - fond) * SZ), QPen(QColor(C["accent"]), 1.5),
                           QBrush(QColor(169, 200, 160, 120)))
                tn_path.lineTo((x1 + larg) * SX, Y(s.tn_arrivee))
            x = x1 + larg
        sc.addPath(tn_path, tn_pen)
        # légende
        yl = max(i.sceneBoundingRect().bottom() for i in sc.items()) + 30
        sc.addLine(0, yl, 40, yl, tn_pen)
        self._t("Terrain naturel", 48, yl, 13, centre=False)
        sc.addLine(170, yl, 210, yl, fe_pen)
        self._t("Fil d'eau gravitaire", 218, yl, 13, centre=False)
        sc.addLine(370, yl, 410, yl, QPen(QColor("#A33B2B"), 3, Qt.DashLine))
        self._t("Refoulement", 418, yl, 13, centre=False)
        self._t("Hauteurs exagérées × 5", 540, yl, 13, C["gris"], centre=False)
        sc.setSceneRect(sc.itemsBoundingRect().adjusted(-40, -40, 40, 40))
        self.fitInView(sc.sceneRect(), Qt.KeepAspectRatio)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.fitInView(self.sc.sceneRect(), Qt.KeepAspectRatio)

    def wheelEvent(self, e):
        f = 1.15 if e.angleDelta().y() > 0 else 1 / 1.15
        self.scale(f, f)

    def image(self, largeur=1800) -> QImage:
        rect = self.sc.sceneRect()
        h = max(1, int(largeur * rect.height() / max(1, rect.width())))
        img = QImage(largeur, h, QImage.Format_ARGB32)
        img.fill(QColor("white"))
        pt = QPainter(img)
        pt.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        self.sc.render(pt, QRectF(0, 0, largeur, h), rect)
        pt.end()
        return img

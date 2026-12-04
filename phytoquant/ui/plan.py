"""Éditeur du plan de positionnement : fond de plan, ouvrages déplaçables, arbres, limites, captages, mesures."""
from __future__ import annotations

import base64
import copy
import math
from typing import Optional

from PySide6.QtCore import Qt, QRectF, QPointF, Signal, QBuffer, QByteArray, QIODevice, QSize
from PySide6.QtGui import (QPen, QBrush, QColor, QFont, QPainter, QPainterPath, QImage, QPixmap, QAction,
                           QActionGroup, QPolygonF)
from PySide6.QtWidgets import (QGraphicsView, QGraphicsScene, QGraphicsSimpleTextItem, QGraphicsRectItem,
                               QGraphicsItem, QGraphicsEllipseItem, QGraphicsPathItem, QGraphicsPixmapItem,
                               QGraphicsLineItem, QMenu, QInputDialog, QWidget, QVBoxLayout, QHBoxLayout, QToolBar,
                               QFileDialog, QMessageBox, QListWidget, QListWidgetItem, QLabel, QSlider, QSplitter)

from ..engine.calcul import Resultat, Unite, fr, rect_unite, rect_maison
from ..engine import geometrie as geo
from .style import C

S = 40.0  # pixels de scène par mètre


def _txt(scene, txt, x, y, taille=11, gras=False, couleur=None, centre=False, z=5):
    it = QGraphicsSimpleTextItem(txt)
    f = QFont()
    f.setPixelSize(int(taille))
    f.setBold(gras)
    it.setFont(f)
    it.setBrush(QColor(couleur or C["encre"]))
    br = it.boundingRect()
    it.setPos(x - (br.width() / 2 if centre else 0), y - br.height() / 2)
    it.setZValue(z)
    scene.addItem(it)
    return it


# ----------------------------------------------------------------------------- objets déplaçables
class ObjetPlan(QGraphicsRectItem):
    def __init__(self, editeur: "EditeurPlan", cle: str, w: float, h: float, unite: Optional[Unite], rot: bool):
        super().__init__(0, 0, w * S, h * S)
        self.editeur, self.cle, self.unite, self.rot = editeur, cle, unite, rot
        self.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable |
                      QGraphicsItem.ItemSendsGeometryChanges | QGraphicsItem.ItemIsFocusable)
        self.setCursor(Qt.OpenHandCursor)
        self.setZValue(2)
        self.alerte = False

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionChange:
            pas = 0.1 * S
            return QPointF(round(value.x() / pas) * pas, round(value.y() / pas) * pas)
        return super().itemChange(change, value)

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(e)
        self.editeur.objet_deplace(self)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_R:
            self.editeur.tourner(self.cle)
        else:
            super().keyPressEvent(e)

    def contextMenuEvent(self, e):
        m = QMenu()
        a_rot = m.addAction("Tourner de 90°  (R)")
        a_dim = m.addAction("Dimensions de l'habitation…") if self.cle == "maison" else None
        choix = m.exec(e.screenPos())
        if choix == a_rot:
            self.editeur.tourner(self.cle)
        elif a_dim is not None and choix == a_dim:
            self.editeur.dimensions_maison()

    def paint(self, p: QPainter, opt, widget=None):
        r = self.rect()
        u = self.unite
        p.setRenderHint(QPainter.Antialiasing)
        if self.cle == "maison":
            p.setPen(QPen(QColor(C["encre"]), 2))
            p.setBrush(QColor(255, 255, 255, 220))
            p.drawRect(r)
            f = QFont()
            f.setPixelSize(14)
            f.setBold(True)
            p.setFont(f)
            p.drawText(r, Qt.AlignCenter, "Habitation")
        elif u.kind == "filtre":
            p.setPen(QPen(QColor(C["gabion"]), 1.2))
            p.setBrush(QColor(C["surface"]))
            p.drawRect(r)
            p.setBrush(QBrush(QColor(C["gabion"]), Qt.BDiagPattern))
            p.drawRect(r)
            t = u.t * S
            couleur = C["roseau"] if u.code in ("FV", "E1") else C["roseau2"]
            for i in range(u.lits):
                if not self.rot:
                    lit = QRectF(t + i * (u.w_lit * S + t), t, u.w_lit * S, u.L_lit * S)
                else:
                    lit = QRectF(t, t + i * (u.w_lit * S + t), u.L_lit * S, u.w_lit * S)
                p.setPen(QPen(QColor(C["accent"]), 1.2))
                p.setBrush(QColor(couleur))
                p.drawRect(lit)
            if u.bande > 0:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(122, 133, 128, 110))
                b = u.bande * S
                p.drawRect(QRectF(t, r.height() - t - b, r.width() - 2 * t, b) if not self.rot else
                           QRectF(r.width() - t - b, t, b, r.height() - 2 * t))
            self._etiquette(p, r, f"{u.code} · {fr(u.surface, 1)} m²")
        elif u.kind == "tranchees":
            n, l, entr, ew = u.tranchees
            p.setPen(QPen(QColor(C["dtu"]), 1, Qt.DashLine))
            p.setBrush(QColor(45, 91, 138, 18))
            p.drawRect(r)
            for i in range(n):
                p.setPen(QPen(QColor(C["dtu"]), 1.2))
                p.setBrush(QColor(C["surface"]))
                if not self.rot:
                    tr = QRectF(1.0 * S, i * entr * S, l * S, ew * S)
                else:
                    tr = QRectF(i * entr * S, 1.0 * S, ew * S, l * S)
                p.drawRect(tr)
                p.setPen(QPen(QColor(C["eau"]), 1.5, Qt.DashLine))
                c = tr.center()
                if not self.rot:
                    p.drawLine(QPointF(tr.left(), c.y()), QPointF(tr.right(), c.y()))
                else:
                    p.drawLine(QPointF(c.x(), tr.top()), QPointF(c.x(), tr.bottom()))
            self._etiquette(p, r, f"Épandage · {n} × {fr(l, 1)} m")
        elif u.kind == "tertre":
            p.setPen(QPen(QColor(C["dtu"]), 1))
            p.setBrush(QColor(169, 200, 160, 70))
            p.drawRect(r)
            sw, sl = u.sommet
            if self.rot:
                sw, sl = sl, sw
            s = QRectF((r.width() - sw * S) / 2, (r.height() - sl * S) / 2, sw * S, sl * S)
            p.setBrush(QColor(C["roseau2"]))
            p.drawRect(s)
            self._etiquette(p, r, f"Tertre · sommet {fr(u.surface, 0)} m²")
        elif u.kind == "massif":
            p.setPen(QPen(QColor(C["dtu"]), 1.2))
            p.setBrush(QColor(233, 220, 180))
            p.drawRect(r)
            pen = QPen(QColor(C["eau"]), 1.2, Qt.DashLine)
            p.setPen(pen)
            n = int((min(u.w, u.L) - 1) // 1) + 1
            for i in range(n):
                if not self.rot:
                    x = (0.5 + i) * S
                    p.drawLine(QPointF(x, 0.2 * S), QPointF(x, r.height() - 0.2 * S))
                else:
                    y = (0.5 + i) * S
                    p.drawLine(QPointF(0.2 * S, y), QPointF(r.width() - 0.2 * S, y))
            self._etiquette(p, r, f"{u.nom} · {fr(u.surface, 0)} m²")
        else:  # cuve
            p.setPen(QPen(QColor(C["encre"]), 1.5))
            p.setBrush(QColor(200, 215, 225))
            p.drawRoundedRect(r, 0.4 * S, 0.4 * S)
            self._etiquette(p, r, u.nom, dedans=True)
        if self.isSelected() or self.alerte:
            p.setPen(QPen(QColor("#A33B2B" if self.alerte else C["accent"]), 2.5, Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            p.drawRect(r.adjusted(-3, -3, 3, 3))

    def _etiquette(self, p, r, texte, dedans=False):
        f = QFont()
        f.setPixelSize(12)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(C["encre"]))
        if dedans:
            p.drawText(r, Qt.AlignCenter | Qt.TextWordWrap, texte)
        else:
            p.drawText(QRectF(r.left(), r.top() - 20, max(r.width(), 260), 18), Qt.AlignLeft | Qt.AlignVCenter, texte)


class PointPlan(QGraphicsEllipseItem):
    RAYONS = {"arbre": 1.2, "captage": 0.5, "rejet": 0.4}

    def __init__(self, editeur, genre, index, x, y):
        r = self.RAYONS[genre] * S
        super().__init__(-r, -r, 2 * r, 2 * r)
        self.editeur, self.genre, self.index = editeur, genre, index
        self.setPos(x * S, y * S)
        self.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable | QGraphicsItem.ItemIsFocusable)
        self.setZValue(3)
        couleurs = {"arbre": ("#3E7D3A", QColor(120, 170, 100, 160)), "captage": ("#1F5F9A", QColor(80, 150, 210, 200)),
                    "rejet": ("#2D5B8A", QColor(C["eau"]))}
        c, b = couleurs[genre]
        self.setPen(QPen(QColor(c), 1.5))
        self.setBrush(b)
        self.setToolTip({"arbre": "Arbre", "captage": "Puits / captage d'eau potable", "rejet": "Point de rejet"}[genre])

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(e)
        self.editeur.point_deplace(self)

    def contextMenuEvent(self, e):
        m = QMenu()
        a = m.addAction("Supprimer")
        if m.exec(e.screenPos()) == a:
            self.editeur.supprimer_point(self.genre, self.index)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            self.editeur.supprimer_point(self.genre, self.index)
        else:
            super().keyPressEvent(e)


class LimitePlan(QGraphicsPathItem):
    def __init__(self, editeur, index, pts):
        path = QPainterPath(QPointF(pts[0][0] * S, pts[0][1] * S))
        for x, y in pts[1:]:
            path.lineTo(x * S, y * S)
        super().__init__(path)
        self.editeur, self.index = editeur, index
        pen = QPen(QColor("#8A4B2E"), 2.5, Qt.DashDotLine)
        self.setPen(pen)
        self.setFlags(QGraphicsItem.ItemIsSelectable | QGraphicsItem.ItemIsFocusable)
        self.setZValue(1)
        self.setToolTip("Limite de propriété (clic droit pour supprimer)")

    def contextMenuEvent(self, e):
        m = QMenu()
        a = m.addAction("Supprimer cette limite")
        if m.exec(e.screenPos()) == a:
            self.editeur.supprimer_limite(self.index)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            self.editeur.supprimer_limite(self.index)


# ----------------------------------------------------------------------------- vue
class VuePlan(QGraphicsView):
    clic = Signal(QPointF)
    double_clic = Signal(QPointF)
    survol = Signal(QPointF)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setBackgroundBrush(QColor(C["surface2"]))
        self.setFrameShape(QGraphicsView.NoFrame)
        self.setMouseTracking(True)
        self.mode = "select"
        self.zoom_manuel = False

    def wheelEvent(self, e):
        f = 1.15 if e.angleDelta().y() > 0 else 1 / 1.15
        self.scale(f, f)
        self.zoom_manuel = True

    def mousePressEvent(self, e):
        if self.mode != "select" and e.button() == Qt.LeftButton:
            self.clic.emit(self.mapToScene(e.position().toPoint()))
            return
        super().mousePressEvent(e)

    def mouseDoubleClickEvent(self, e):
        if self.mode != "select":
            self.double_clic.emit(self.mapToScene(e.position().toPoint()))
            return
        super().mouseDoubleClickEvent(e)

    def mouseMoveEvent(self, e):
        self.survol.emit(self.mapToScene(e.position().toPoint()))
        super().mouseMoveEvent(e)


class EditeurPlan(QWidget):
    modifie = Signal()
    statut = Signal(str)

    AIDE = {
        "select": "Glissez les ouvrages pour les placer (pas de 10 cm). Touche R ou clic droit : tourner. Molette : zoom.",
        "arbre": "Cliquez pour placer un arbre.",
        "captage": "Cliquez pour placer un puits ou captage d'eau potable (cercle de 35 m).",
        "rejet": "Cliquez pour placer le point de rejet (fossé, réseau).",
        "limite": "Cliquez les points de la limite de propriété ; double-clic pour terminer.",
        "mesure": "Cliquez deux points pour mesurer une distance.",
        "calibrer": "Cliquez deux points dont vous connaissez la distance réelle sur le fond de plan.",
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.plan: dict = {}
        self.r: Optional[Resultat] = None
        self.scene = QGraphicsScene(self)
        self.vue = VuePlan()
        self.vue.setScene(self.scene)
        self.vue.clic.connect(self._clic)
        self.vue.double_clic.connect(self._double_clic)
        self.vue.survol.connect(self._survol)
        self._pts_temp = []
        self._temp_items = []
        self._premier = True

        tb = QToolBar()
        tb.setToolButtonStyle(Qt.ToolButtonTextOnly)
        grp = QActionGroup(self)
        for mode, lib in [("select", "Sélection"), ("arbre", "+ Arbre"), ("captage", "+ Captage"), ("rejet", "+ Point de rejet"),
                          ("limite", "Tracer une limite"), ("mesure", "Mesurer"), ("calibrer", "Caler l'échelle")]:
            a = QAction(lib, self)
            a.setCheckable(True)
            a.setData(mode)
            if mode == "select":
                a.setChecked(True)
            a.triggered.connect(lambda _=False, m=mode: self.changer_mode(m))
            grp.addAction(a)
            tb.addAction(a)
        tb.addSeparator()
        tb.addAction("Disposition auto", self.disposition_auto)
        tb.addAction("Ajuster", self.ajuster)
        tb2 = QToolBar()
        tb2.setToolButtonStyle(Qt.ToolButtonTextOnly)
        tb2.addWidget(QLabel("  Fond de plan : "))
        tb2.addAction("Photo aérienne IGN + cadastre…", self.fond_ign)
        tb2.addAction("PDF / image…", self.importer_fond)
        tb2.addAction("DXF…", self.importer_dxf)
        tb2.addAction("Lire le plan avec l'IA…", self.lire_plan_ia)
        tb2.addAction("Retirer", self.retirer_fond)
        tb2.addSeparator()
        tb2.addAction("Exporter en DXF…", self.exporter_dxf)
        self.contexte = None          # fonction fournie par la fenêtre : () -> (Resultat, réglages)
        self.opacite = QSlider(Qt.Horizontal)
        self.opacite.setRange(10, 100)
        self.opacite.setValue(55)
        self.opacite.setFixedWidth(90)
        self.opacite.setToolTip("Opacité du fond de plan")
        self.opacite.valueChanged.connect(self._opacite)
        tb2.addWidget(QLabel("  Opacité "))
        tb2.addWidget(self.opacite)

        self.aide = QLabel(self.AIDE["select"])
        self.aide.setStyleSheet(f"color:{C['gris']};padding:2px 6px")
        self.liste = QListWidget()
        self.liste.setMinimumWidth(300)
        self.liste.setMaximumWidth(380)
        self.liste.setWordWrap(True)
        split = QSplitter()
        split.addWidget(self.vue)
        split.addWidget(self.liste)
        split.setStretchFactor(0, 1)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        lay.addWidget(tb)
        lay.addWidget(tb2)
        lay.addWidget(self.aide)
        lay.addWidget(split, 1)

    # ------------------------------------------------------------------ modes
    def changer_mode(self, m):
        self.vue.mode = m
        self._pts_temp = []
        self._effacer_temp()
        self.vue.setDragMode(QGraphicsView.ScrollHandDrag if m == "select" else QGraphicsView.NoDrag)
        self.vue.viewport().setCursor(Qt.ArrowCursor if m == "select" else Qt.CrossCursor)
        self.aide.setText(self.AIDE[m])

    def _effacer_temp(self):
        for it in self._temp_items:
            if it.scene():
                self.scene.removeItem(it)
        self._temp_items = []

    def _m(self, pt: QPointF):
        return (round(pt.x() / S, 2), round(pt.y() / S, 2))

    def _survol(self, pt):
        x, y = self._m(pt)
        msg = f"x = {fr(x)} m · y = {fr(y)} m"
        if self.vue.mode in ("mesure", "calibrer", "limite") and self._pts_temp:
            d = geo.dist_pt_pt(self._pts_temp[-1], (x, y))
            msg += f" · distance {fr(d)} m"
        self.statut.emit(msg)

    def _clic(self, pt):
        x, y = self._m(pt)
        m = self.vue.mode
        if m in ("arbre", "captage"):
            cle = "arbres" if m == "arbre" else "captages"
            self.plan.setdefault(cle, []).append([x, y])
            self._changer()
        elif m == "rejet":
            self.plan["rejet"] = [x, y]
            self._changer()
        elif m == "limite":
            self._pts_temp.append((x, y))
            if len(self._pts_temp) >= 2:
                a, b = self._pts_temp[-2], self._pts_temp[-1]
                it = self.scene.addLine(a[0] * S, a[1] * S, b[0] * S, b[1] * S, QPen(QColor("#8A4B2E"), 2, Qt.DashLine))
                self._temp_items.append(it)
        elif m in ("mesure", "calibrer"):
            self._pts_temp.append((x, y))
            if len(self._pts_temp) == 2:
                a, b = self._pts_temp
                d = geo.dist_pt_pt(a, b)
                self._effacer_temp()
                it = self.scene.addLine(a[0] * S, a[1] * S, b[0] * S, b[1] * S, QPen(QColor("#A33B2B"), 2))
                self._temp_items.append(it)
                self._temp_items.append(_txt(self.scene, f"{fr(d)} m", (a[0] + b[0]) / 2 * S, (a[1] + b[1]) / 2 * S - 12, 13, True, "#A33B2B", True, 9))
                self._pts_temp = []
                if m == "calibrer":
                    self._caler(d)
                else:
                    self.statut.emit(f"Distance mesurée : {fr(d)} m")

    def _double_clic(self, pt):
        if self.vue.mode == "limite" and len(self._pts_temp) >= 2:
            self.plan.setdefault("limites", []).append([list(p) for p in self._pts_temp])
            self._pts_temp = []
            self._effacer_temp()
            self._changer()

    def _caler(self, d_mesure):
        fond = self.plan.get("fond")
        if not fond:
            QMessageBox.information(self, "PhytoQuant", "Importez d'abord un fond de plan.")
            return
        reel, ok = QInputDialog.getDouble(self, "Caler l'échelle", f"Distance mesurée : {fr(d_mesure)} m.\n"
                                          "Distance réelle entre ces deux points (m) :", round(d_mesure, 2), 0.01, 100000, 2)
        if ok and d_mesure > 0:
            fond["m_par_px"] = fond["m_par_px"] * reel / d_mesure
            self.statut.emit(f"Échelle calée : 1 pixel du fond = {fr(fond['m_par_px'] * 100, 2)} cm")
            self._changer()
        self.changer_mode("select")

    # ------------------------------------------------------------------ fond
    def importer_fond(self):
        chemin, _ = QFileDialog.getOpenFileName(self, "Importer un fond de plan", "",
                                                "Plans (*.pdf *.png *.jpg *.jpeg *.bmp *.tif *.tiff)")
        if not chemin:
            return
        img = QImage()
        m_par_px = None
        if chemin.lower().endswith(".pdf"):
            try:
                from PySide6.QtPdf import QPdfDocument
            except ImportError:
                QMessageBox.warning(self, "PhytoQuant", "La lecture des PDF n'est pas disponible ; exportez le plan en image.")
                return
            doc = QPdfDocument(self)
            doc.load(chemin)
            n = doc.pageCount()
            if n < 1:
                QMessageBox.warning(self, "PhytoQuant", "Ce PDF ne peut pas être lu.")
                return
            page = 0
            if n > 1:
                page, ok = QInputDialog.getInt(self, "Page du PDF", f"Ce PDF contient {n} pages. Page à importer :", 1, 1, n)
                if not ok:
                    return
                page -= 1
            taille = doc.pagePointSize(page)
            dpi = 150
            img = doc.render(page, QSize(int(taille.width() * dpi / 72), int(taille.height() * dpi / 72)))
            m_par_px = 0.0254 / dpi * 200      # hypothèse : plan au 1/200, à caler
        else:
            img.load(chemin)
        if img.isNull():
            QMessageBox.warning(self, "PhytoQuant", "Image illisible.")
            return
        if img.width() > 4000:
            img = img.scaledToWidth(4000, Qt.SmoothTransformation)
        if m_par_px is None:
            m_par_px = 40.0 / max(1, img.width())
        ba = QByteArray()
        buf = QBuffer(ba)
        buf.open(QIODevice.WriteOnly)
        img.save(buf, "PNG")
        self.plan["fond"] = {"png": base64.b64encode(bytes(ba)).decode("ascii"), "m_par_px": m_par_px,
                             "opacite": self.opacite.value() / 100}
        self._changer()
        QMessageBox.information(self, "Fond de plan importé",
                                "Calez maintenant l'échelle : outil « Caler l'échelle », cliquez deux points dont vous "
                                "connaissez la distance (une cote du plan), puis saisissez cette distance.")
        self.ajuster()

    def retirer_fond(self):
        if self.plan.pop("fond", None) is not None:
            self._changer()

    def _opacite(self, v):
        if self.plan.get("fond"):
            self.plan["fond"]["opacite"] = v / 100
            for it in self.scene.items():
                if isinstance(it, QGraphicsPixmapItem):
                    it.setOpacity(v / 100)

    # ------------------------------------------------------------------ fonds : IGN, DXF, IA
    def _definir_fond(self, img: QImage, m_par_px: float, x: float = 0.0, y: float = 0.0, source: str = ""):
        if img.width() > 4000:
            f = 4000 / img.width()
            img = img.scaledToWidth(4000, Qt.SmoothTransformation)
            m_par_px /= f
        ba = QByteArray()
        buf = QBuffer(ba)
        buf.open(QIODevice.WriteOnly)
        img.save(buf, "PNG")
        self.plan["fond"] = {"png": base64.b64encode(bytes(ba)).decode("ascii"), "m_par_px": m_par_px, "x": x, "y": y,
                             "opacite": self.opacite.value() / 100, "source": source}
        self._premier = True
        self._changer()

    def fond_ign(self):
        from .dialogues import DialogueIGN
        from ..engine import geo_web as G
        from .tache import lancer
        r = self.r
        adresse = " ".join(x for x in [r.p.adresse, r.p.commune] if x) if r else ""
        d = DialogueIGN(adresse, self)
        if not d.exec():
            return
        choix = d.choix_resultat()
        if not choix:
            return
        label, lat, lon = choix
        taille, couche, cadastre, limites = d.taille.value(), d.couche.currentData(), d.cadastre.isChecked(), d.limites.isChecked()
        m = self.plan.get("maison") or {"x": 0, "y": 0, "w": 10, "h": 8}
        cx, cy = m.get("x", 0) + m.get("w", 10) / 2, m.get("y", 0) + m.get("h", 8) / 2
        W, H = taille, taille * 0.75
        ppm = 8.0 if taille <= 200 else 4.0

        def travail():
            img = G.image_wms(couche, lat, lon, W, H, ppm)
            cad = G.image_wms("cadastre", lat, lon, W, H, ppm) if cadastre else None
            parc = None
            if limites:
                try:
                    parc = G.parcelle(lat, lon)
                except G.ErreurReseau:
                    parc = None
            return img, cad, parc

        def fini(res, err):
            if err:
                QMessageBox.warning(self, "Fond IGN", err)
                return
            img_b, cad_b, parc = res
            img = QImage.fromData(img_b)
            if img.isNull():
                QMessageBox.warning(self, "Fond IGN", "Image IGN illisible.")
                return
            img = img.convertToFormat(QImage.Format_ARGB32)
            if cad_b:
                cad = QImage.fromData(cad_b)
                if not cad.isNull():
                    pt = QPainter(img)
                    pt.drawImage(QRectF(0, 0, img.width(), img.height()), cad)
                    pt.end()
            self.plan["geo"] = {"lat": lat, "lon": lon, "ox": cx, "oy": cy, "adresse": label}
            if parc:
                anneaux, props = parc
                lims = []
                for a in anneaux:
                    pts = []
                    for la, lo in a:
                        x, y = G.vers_local(la, lo, lat, lon)
                        pts.append([round(x + cx, 2), round(y + cy, 2)])
                    if len(pts) >= 3:
                        lims.append(pts)
                if lims:
                    self.plan["limites"] = lims
                    self.plan["parcelle"] = {k: props.get(k) for k in ("section", "numero", "contenance", "code_insee") if k in props}
            self._definir_fond(img, 1 / ppm, cx - W / 2, cy - H / 2, "IGN " + label)
            msg = f"Fond IGN centré sur : {label}."
            if parc:
                pr = self.plan.get("parcelle", {})
                msg += f"\nParcelle {pr.get('section', '')} {pr.get('numero', '')} ({pr.get('contenance', '?')} m²) tracée comme limite de propriété."
            elif limites:
                msg += "\nLa parcelle n'a pas pu être récupérée : tracez les limites à la main."
            msg += "\nPlacez maintenant l'habitation sur la photo, puis les ouvrages."
            QMessageBox.information(self, "Fond IGN", msg)

        lancer(self, travail, rappel=fini)

    def importer_dxf(self):
        from ..engine import dxf as D
        chemin, _ = QFileDialog.getOpenFileName(self, "Importer un plan DXF", "", "Plans DXF (*.dxf)")
        if not chemin:
            return
        unites = {"Automatique (d'après le fichier)": 0.0, "Mètres": 1.0, "Centimètres": 0.01, "Millimètres": 0.001}
        u, ok = QInputDialog.getItem(self, "Unités du DXF", "Unités du dessin :", list(unites), 0, False)
        if not ok:
            return
        try:
            prims, (x0, y0, x1, y1), k = D.lire_dxf(chemin, unites[u])
        except Exception as ex:
            QMessageBox.warning(self, "PhytoQuant", f"DXF illisible : {ex}")
            return
        larg, haut = max(1.0, x1 - x0), max(1.0, y1 - y0)
        if larg > 2000 or haut > 2000:
            QMessageBox.warning(self, "PhytoQuant", f"Le dessin mesure {fr(larg, 0)} × {fr(haut, 0)} m : vérifiez les unités choisies.")
        ppm = min(20.0, 3800 / max(larg, haut))
        marge = 2.0
        img = QImage(int((larg + 2 * marge) * ppm), int((haut + 2 * marge) * ppm), QImage.Format_ARGB32)
        img.fill(QColor("white"))
        pt = QPainter(img)
        pt.setRenderHint(QPainter.Antialiasing)
        pt.setPen(QPen(QColor(40, 40, 40), max(1.0, ppm * 0.05)))
        X = lambda x: (x - x0 + marge) * ppm
        Y = lambda y: (y - y0 + marge) * ppm
        f = QFont()
        for pr in prims:
            if pr[0] == "L":
                pt.drawLine(QPointF(X(pr[1]), Y(pr[2])), QPointF(X(pr[3]), Y(pr[4])))
            elif pr[0] == "C":
                pt.drawEllipse(QPointF(X(pr[1]), Y(pr[2])), pr[3] * ppm, pr[3] * ppm)
            elif pr[0] == "A":
                rr = pr[3] * ppm
                a1, a2 = pr[4], pr[5]
                etendue = (a2 - a1) % 360 or 360
                pt.drawArc(QRectF(X(pr[1]) - rr, Y(pr[2]) - rr, 2 * rr, 2 * rr), int(a1 * 16), int(etendue * 16))
            elif pr[0] == "T" and pr[3] * ppm >= 4:
                f.setPixelSize(max(4, int(pr[3] * ppm)))
                pt.setFont(f)
                pt.drawText(QPointF(X(pr[1]), Y(pr[2])), str(pr[4])[:80])
        pt.end()
        self._definir_fond(img, 1 / ppm, x0 - marge, y0 - marge, "DXF")
        self.ajuster()

    def exporter_dxf(self):
        from ..engine import dxf as D
        if not self.r:
            return
        chemin, _ = QFileDialog.getSaveFileName(self, "Exporter le plan en DXF", "Plan_PhytoQuant.dxf", "Plan DXF (*.dxf)")
        if chemin:
            if not chemin.lower().endswith(".dxf"):
                chemin += ".dxf"
            D.exporter_dxf(self.r, chemin)
            self.statut.emit(f"Plan exporté en DXF (mètres) : {chemin}")

    def lire_plan_ia(self):
        from ..engine import ia as IA
        from .tache import lancer
        fond = self.plan.get("fond")
        if not fond or not fond.get("png"):
            QMessageBox.information(self, "Lecture du plan", "Importez d'abord le plan (PDF ou image) comme fond.")
            return
        reg = self.contexte()[1] if self.contexte else {}
        cle = reg.get("ia", {}).get("cle_gemini", "")
        modele = reg.get("ia", {}).get("modele", "")
        img = QImage.fromData(base64.b64decode(fond["png"]))
        envoi = img.scaledToWidth(min(img.width(), 1800), Qt.SmoothTransformation)
        ratio = img.width() / envoi.width()
        ba = QByteArray()
        buf = QBuffer(ba)
        buf.open(QIODevice.WriteOnly)
        envoi.save(buf, "PNG")

        def fini(d, err):
            if err:
                QMessageBox.warning(self, "Lecture du plan", err)
                return
            mpp = fond["m_par_px"]
            fx, fy = fond.get("x", 0), fond.get("y", 0)
            msg = []
            ech = d.get("echelle")
            try:
                if ech and float(ech.get("distance_m") or 0) > 0:
                    dpx = math.hypot(float(ech["x2"]) - float(ech["x1"]), float(ech["y2"]) - float(ech["y1"])) * ratio
                    if dpx > 5:
                        mpp = float(ech["distance_m"]) / dpx
                        fond["m_par_px"] = mpp
                        msg.append(f"Échelle calée sur une cote de {fr(float(ech['distance_m']), 2)} m.")
            except (TypeError, ValueError, KeyError):
                pass
            M = lambda x, y: (round(fx + float(x) * ratio * mpp, 2), round(fy + float(y) * ratio * mpp, 2))
            try:
                mz = d.get("maison")
                if mz:
                    x, y = M(mz["x"], mz["y"])
                    self.plan["maison"] = {"x": x, "y": y, "w": round(float(mz["w"]) * ratio * mpp, 2), "h": round(float(mz["h"]) * ratio * mpp, 2)}
                    msg.append("Habitation repérée.")
                lims = [[list(M(*q)) for q in l] for l in (d.get("limites") or []) if len(l) >= 2]
                if lims:
                    self.plan["limites"] = lims
                    msg.append(f"{len(lims)} limite(s) de propriété.")
                arb = [list(M(*q)) for q in (d.get("arbres") or [])]
                if arb:
                    self.plan["arbres"] = arb
                    msg.append(f"{len(arb)} arbre(s).")
                pts = [list(M(*q)) for q in (d.get("puits") or [])]
                if pts:
                    self.plan["captages"] = pts
                    msg.append(f"{len(pts)} puits ou captage(s).")
            except (TypeError, ValueError, KeyError) as ex:
                msg.append(f"Une partie de la réponse n'a pas pu être utilisée ({ex}).")
            self._changer()
            QMessageBox.information(self, "Lecture du plan par l'IA",
                                    "Estimation de l'IA, à vérifier et corriger sur le plan :\n\n" + "\n".join(msg or ["Rien de sûr n'a été repéré."]) +
                                    ("\n\n" + str(d.get("commentaire")) if d.get("commentaire") else ""))

        lancer(self, IA.lire_plan, cle, modele, bytes(ba), envoi.width(), envoi.height(), rappel=fini)

    # ------------------------------------------------------------------ données
    def charger(self, plan: dict):
        self.plan = copy.deepcopy(plan or {})
        f = self.plan.get("fond")
        if f:
            self.opacite.blockSignals(True)
            self.opacite.setValue(int(f.get("opacite", 0.55) * 100))
            self.opacite.blockSignals(False)
        self._premier = True

    def _changer(self):
        self.modifie.emit()

    def objet_deplace(self, it: ObjetPlan):
        x, y = round(it.pos().x() / S, 2), round(it.pos().y() / S, 2)
        if it.cle == "maison":
            m = self.plan.setdefault("maison", {"w": 10, "h": 8})
            if (m.get("x"), m.get("y")) == (x, y):
                return
            m["x"], m["y"] = x, y
        else:
            o = self.plan.setdefault("objets", {}).setdefault(it.cle, {})
            if (o.get("x"), o.get("y")) == (x, y):
                return
            o["x"], o["y"] = x, y
        self._changer()

    def point_deplace(self, it: PointPlan):
        x, y = round(it.pos().x() / S, 2), round(it.pos().y() / S, 2)
        if it.genre == "rejet":
            self.plan["rejet"] = [x, y]
        else:
            self.plan["arbres" if it.genre == "arbre" else "captages"][it.index] = [x, y]
        self._changer()

    def supprimer_point(self, genre, index):
        if genre == "rejet":
            self.plan.pop("rejet", None)
        else:
            lst = self.plan.get("arbres" if genre == "arbre" else "captages", [])
            if 0 <= index < len(lst):
                lst.pop(index)
        self._changer()

    def supprimer_limite(self, index):
        lst = self.plan.get("limites", [])
        if 0 <= index < len(lst):
            lst.pop(index)
            self._changer()

    def tourner(self, cle):
        if cle == "maison":
            m = self.plan.setdefault("maison", {"x": 0, "y": 0, "w": 10, "h": 8})
            m["w"], m["h"] = m.get("h", 8), m.get("w", 10)
        else:
            o = self.plan.setdefault("objets", {}).setdefault(cle, {"x": 0, "y": 0})
            o["rot"] = not o.get("rot", False)
        self._changer()

    def dimensions_maison(self):
        m = self.plan.setdefault("maison", {"x": 0, "y": 0, "w": 10, "h": 8})
        w, ok = QInputDialog.getDouble(self, "Habitation", "Longueur (m) :", m.get("w", 10), 1, 200, 2)
        if not ok:
            return
        h, ok = QInputDialog.getDouble(self, "Habitation", "Largeur (m) :", m.get("h", 8), 1, 200, 2)
        if ok:
            m["w"], m["h"] = w, h
            self._changer()

    def disposition_auto(self):
        self.plan.pop("objets", None)
        self.plan.pop("maison", None)
        if self.r:
            self._completer_positions(self.r, force=True)
        self._changer()

    def _completer_positions(self, r: Resultat, force=False) -> bool:
        """Place les ouvrages qui n'ont pas encore de position. Renvoie True si le plan a changé."""
        p = r.p
        change = False
        m = self.plan.get("maison")
        if not m or "x" not in m:
            self.plan["maison"] = {"x": 0.0, "y": 0.0, "w": (m or {}).get("w", 10), "h": (m or {}).get("h", 8)}
            change = True
        m = self.plan["maison"]
        obj = self.plan.setdefault("objets", {})
        x = m["x"] + m["w"] + p.d1
        y0 = m["y"]
        bas = m["y"] + m["h"]
        for u in r.unites:
            if u.code in obj and not force:
                o = obj[u.code]
                bas = max(bas, o["y"] + (u.w if o.get("rot") else u.L))
                x = max(x, o["x"] + (u.L if o.get("rot") else u.w) + p.d2)
                continue
            if u.exutoire:
                obj[u.code] = {"x": round(m["x"] + m["w"] + p.d1, 1), "y": round(bas + p.d3, 1), "rot": False}
            else:
                obj[u.code] = {"x": round(x, 1), "y": round(y0, 1), "rot": False}
                x += u.w + p.d2
                bas = max(bas, y0 + u.L)
            change = True
        return change

    # ------------------------------------------------------------------ dessin
    def dessiner(self, r: Resultat) -> bool:
        """Redessine le plan ; renvoie True si des positions ont été ajoutées (premier placement)."""
        self.r = r
        ajoute = self._completer_positions(r)
        # le calcul utilise le plan passé dans les paramètres : on lui transmet les positions complétées
        r.p.plan = self.plan
        sc = self.scene
        self._temp_items = []
        sc.clear()
        fond = self.plan.get("fond")
        if fond and fond.get("png"):
            pm = QPixmap()
            pm.loadFromData(base64.b64decode(fond["png"]))
            it = QGraphicsPixmapItem(pm)
            it.setScale(fond["m_par_px"] * S)
            it.setPos(fond.get("x", 0) * S, fond.get("y", 0) * S)
            it.setOpacity(fond.get("opacite", 0.55))
            it.setZValue(-10)
            sc.addItem(it)
        # grille 1 m discrète si pas de fond
        mx = rect_maison(r)
        en_alerte = {c.objet.split(" ↔ ")[0] for c in r.controles if not c.ok}
        it = ObjetPlan(self, "maison", mx[2], mx[3], None, False)
        it.setPos(mx[0] * S, mx[1] * S)
        sc.addItem(it)
        rects = {"maison": mx}
        for u in r.unites:
            rc = rect_unite(r, u)
            if not rc:
                continue
            rects[u.code] = rc
            o = self.plan["objets"][u.code]
            it = ObjetPlan(self, u.code, rc[2], rc[3], u, bool(o.get("rot")))
            it.setPos(rc[0] * S, rc[1] * S)
            it.alerte = u.nom in en_alerte
            sc.addItem(it)
        # liaisons
        chaine = ["maison"] + [u.code for u in r.unites]
        pen = QPen(QColor(C["eau"]), 3, Qt.SolidLine, Qt.RoundCap)
        for i, (cle, L) in enumerate(r.longueurs.items()):
            a, b = cle.split(">")
            ra = rects.get(a)
            if b == "rejet":
                rej = self.plan.get("rejet")
                if not (ra and rej):
                    continue
                pa = _plus_proche(ra, (rej[0], rej[1]))
                pb = (rej[0], rej[1])
            else:
                rb = rects.get(b)
                if not (ra and rb):
                    continue
                pa, pb = _paire_proche(ra, rb)
            sc.addLine(pa[0] * S, pa[1] * S, pb[0] * S, pb[1] * S, pen).setZValue(1)
            _txt(sc, f"{fr(L, 1)} m", (pa[0] + pb[0]) / 2 * S, (pa[1] + pb[1]) / 2 * S - 10, 11, True, C["eau"], True)
        # obstacles
        for i, a in enumerate(self.plan.get("arbres", [])):
            sc.addItem(PointPlan(self, "arbre", i, a[0], a[1]))
        for i, c in enumerate(self.plan.get("captages", [])):
            sc.addItem(PointPlan(self, "captage", i, c[0], c[1]))
        if self.plan.get("rejet"):
            rj = self.plan["rejet"]
            sc.addItem(PointPlan(self, "rejet", 0, rj[0], rj[1]))
            _txt(sc, "Rejet", rj[0] * S + 14, rj[1] * S, 11, True, C["dtu"])
        for i, l in enumerate(self.plan.get("limites", [])):
            if len(l) >= 2:
                sc.addItem(LimitePlan(self, i, l))
        # échelle et titre, calés sur les ouvrages (pas sur les cercles de 35 m)
        br = QRectF()
        for it in sc.items():
            if isinstance(it, (ObjetPlan, PointPlan, LimitePlan)):
                br = br.united(it.sceneBoundingRect())
        y0 = br.bottom() + 40
        x0 = br.left()
        ech = 5 if br.width() / S < 60 else 10
        p2 = QPen(QColor(C["encre"]), 2)
        sc.addLine(x0, y0, x0 + ech * S, y0, p2)
        sc.addLine(x0, y0 - 5, x0, y0 + 5, p2)
        sc.addLine(x0 + ech * S, y0 - 5, x0 + ech * S, y0 + 5, p2)
        _txt(sc, f"{ech} m", x0 + ech * S + 8, y0, 11, False, C["gris"])
        _txt(sc, f"{r.filiere['nom']} · {r.modele} EH", x0, br.top() - 40, 14, True)
        for c in self.plan.get("captages", []):
            cer = sc.addEllipse(QRectF((c[0] - 35) * S, (c[1] - 35) * S, 70 * S, 70 * S),
                                QPen(QColor("#1F5F9A"), 1.5, Qt.DashLine), Qt.NoBrush)
            cer.setZValue(0)
            _txt(sc, "35 m", c[0] * S, (c[1] - 35) * S - 10, 11, False, "#1F5F9A", True)
        sc.setSceneRect(sc.itemsBoundingRect().adjusted(-200, -200, 200, 200))
        self._liste(r)
        if self._premier or not self.vue.zoom_manuel:
            self.ajuster()
            self._premier = False
        return ajoute

    def _liste(self, r: Resultat):
        self.liste.clear()

        def titre(t):
            it = QListWidgetItem(t)
            f = it.font()
            f.setBold(True)
            it.setFont(f)
            it.setForeground(QColor(C["accent"]))
            self.liste.addItem(it)

        titre("LIAISONS" + (" (mesurées sur le plan)" if r.p.dist_plan else " (saisies)"))
        for cle, L in r.longueurs.items():
            a, b = cle.split(">")
            noms = {"maison": "Habitation", "rejet": "Rejet"} | {u.code: u.nom for u in r.unites}
            self.liste.addItem(f"{noms.get(a, a)} → {noms.get(b, b)} : {fr(L, 1)} m")
        titre("DISTANCES RÉGLEMENTAIRES")
        if not r.controles:
            self.liste.addItem("Placez arbres, limites et captages pour vérifier les distances.")
        for c in r.controles:
            it = QListWidgetItem(f"{'✔' if c.ok else '✖'} {c.objet} : {fr(c.mesure, 1)} m (min. {fr(c.minimum, 0)} m)")
            it.setForeground(QColor("#2E7D4F" if c.ok else "#A33B2B"))
            it.setToolTip(c.texte)
            self.liste.addItem(it)
        titre("OUVRAGES")
        for u in r.unites:
            self.liste.addItem(f"{u.nom} : {fr(u.w, 2)} × {fr(u.L, 2)} m hors tout")

    def ajuster(self):
        self.vue.zoom_manuel = False
        items = [i for i in self.scene.items() if not isinstance(i, QGraphicsPixmapItem) and i.zValue() > -5
                 and not (isinstance(i, QGraphicsEllipseItem) and not isinstance(i, PointPlan))]
        if not items and self.scene.items():
            items = self.scene.items()
        r = QRectF()
        for i in items:
            r = r.united(i.sceneBoundingRect())
        if r.isNull():
            r = self.scene.itemsBoundingRect()
        self.vue.fitInView(r.adjusted(-40, -40, 40, 40), Qt.KeepAspectRatio)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if not self.vue.zoom_manuel:
            self.ajuster()

    def image(self, largeur=2000) -> QImage:
        rect = QRectF()
        for it in self.scene.items():
            if not (isinstance(it, QGraphicsEllipseItem) and not isinstance(it, PointPlan)) and not isinstance(it, QGraphicsPixmapItem):
                rect = rect.united(it.sceneBoundingRect())
        rect = rect.adjusted(-20, -20, 20, 20)
        if rect.height() > rect.width() * 0.75:      # format paysage pour les documents
            extra = rect.height() / 0.75 - rect.width()
            rect = rect.adjusted(-extra / 2, 0, extra / 2, 0)
        for it in self.scene.selectedItems():
            it.setSelected(False)
        h = max(1, int(largeur * rect.height() / max(1, rect.width())))
        img = QImage(largeur, h, QImage.Format_ARGB32)
        img.fill(QColor("white"))
        pt = QPainter(img)
        pt.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
        self.scene.render(pt, QRectF(0, 0, largeur, h), rect)
        pt.end()
        return img


def _plus_proche(r, p):
    x, y, w, h = r
    return (min(max(p[0], x), x + w), min(max(p[1], y), y + h))


def _paire_proche(a, b):
    ca = (a[0] + a[2] / 2, a[1] + a[3] / 2)
    pb = _plus_proche(b, ca)
    pa = _plus_proche(a, pb)
    pb = _plus_proche(b, pa)
    return pa, pb

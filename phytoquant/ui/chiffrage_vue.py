"""Onglets Chiffrage, Planning et Comparatif."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal, QRectF
from PySide6.QtGui import QColor, QFont, QPen, QBrush, QPainter
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem, QHeaderView,
                               QAbstractItemView, QLabel, QPushButton, QGridLayout, QFrame, QGraphicsView,
                               QGraphicsScene, QSplitter)

from ..engine.calcul import fr, Resultat
from ..engine.chiffrage import Chiffrage
from .style import C


def _item(txt, droite=False, gras=False, couleur=None, fond=None):
    it = QTableWidgetItem(txt)
    if droite:
        it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
    if gras:
        f = it.font()
        f.setBold(True)
        it.setFont(f)
    if couleur:
        it.setForeground(QColor(couleur))
    if fond:
        it.setBackground(QColor(fond))
    return it


def _table(entetes, etirer=(1,)):
    t = QTableWidget(0, len(entetes))
    t.setHorizontalHeaderLabels(entetes)
    t.verticalHeader().setVisible(False)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setShowGrid(False)
    h = t.horizontalHeader()
    for i in range(len(entetes)):
        h.setSectionResizeMode(i, QHeaderView.Stretch if i in etirer else QHeaderView.ResizeToContents)
    return t


def euros(x):
    return fr(x, 2) + " €"


class Chiffre(QFrame):
    def __init__(self, cle):
        super().__init__()
        self.setObjectName("tuile")
        l = QVBoxLayout(self)
        l.setContentsMargins(10, 6, 10, 6)
        l.setSpacing(0)
        k = QLabel(cle.upper())
        k.setObjectName("tuileK")
        self.v = QLabel("—")
        self.v.setObjectName("tuileV")
        l.addWidget(k)
        l.addWidget(self.v)


class VueChiffrage(QWidget):
    devis = Signal()
    bons = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)
        g = QGridLayout()
        g.setSpacing(8)
        self.c = {}
        for i, k in enumerate(["Fournitures", "Main-d'œuvre", "Matériel et locations", "Déboursé sec",
                               "Frais généraux + marge", "Prix de vente HT", "Total TTC", "Coefficient"]):
            w = Chiffre(k)
            self.c[k] = w
            g.addWidget(w, i // 4, i % 4)
        lay.addLayout(g)
        self.manque = QLabel()
        self.manque.setWordWrap(True)
        self.manque.setStyleSheet("background:#FBEBD2;color:#9A5B00;border-radius:4px;padding:6px 10px;")
        self.manque.hide()
        lay.addWidget(self.manque)
        bar = QHBoxLayout()
        self.info = QLabel()
        self.info.setStyleSheet(f"color:{C['gris']}")
        bar.addWidget(self.info, 1)
        b1 = QPushButton("Devis PDF…")
        b1.clicked.connect(self.devis)
        b2 = QPushButton("Bons de commande PDF…")
        b2.setObjectName("secondaire")
        b2.clicked.connect(self.bons)
        bar.addWidget(b2)
        bar.addWidget(b1)
        lay.addLayout(bar)
        self.t = _table(["Lot", "Désignation", "Qté posée", "U", "Qté commandée", "Conditionnement", "Fournisseur",
                         "PU achat", "Fournitures", "Heures", "Main-d'œuvre", "Déboursé sec"], etirer=())
        self.t.horizontalHeader().setSectionResizeMode(1, QHeaderView.Interactive)
        self.t.setColumnWidth(1, 330)
        self.t.setWordWrap(False)
        lay.addWidget(self.t, 1)

    def remplir(self, ch: Chiffrage):
        self.c["Fournitures"].v.setText(euros(ch.fournitures))
        self.c["Main-d'œuvre"].v.setText(euros(ch.main_oeuvre))
        self.c["Matériel et locations"].v.setText(euros(ch.materiel + ch.total_locations))
        self.c["Déboursé sec"].v.setText(euros(ch.debourse_sec))
        self.c["Frais généraux + marge"].v.setText(euros(ch.frais_generaux + ch.marge))
        self.c["Prix de vente HT"].v.setText(euros(ch.prix_vente_ht))
        self.c["Total TTC"].v.setText(euros(ch.ttc))
        self.c["Coefficient"].v.setText(fr(ch.coefficient, 3))
        self.info.setText(f"{fr(ch.heures, 0)} h de main-d'œuvre à {fr(ch.taux_horaire, 2)} €/h · {fr(ch.jours, 1)} jours "
                          f"pour une équipe de {ch.effectif} · TVA {fr(ch.tva_taux, 1)} %. Prix et réglages modifiables "
                          f"dans « Prix » et « Réglages ».")
        if ch.manquants:
            self.manque.setText("Articles absents de la bibliothèque de prix (comptés à 0 €) : " + ", ".join(ch.manquants))
            self.manque.show()
        else:
            self.manque.hide()
        t = self.t
        t.setRowCount(0)
        for l in ch.lignes:
            i = t.rowCount()
            t.insertRow(i)
            vals = [l.lot, l.designation, fr(l.quantite, 2), l.unite, fr(l.q_commande, 2), l.conditionnement, l.fournisseur,
                    euros(l.prix_achat), euros(l.fournitures), fr(l.heures, 1), euros(l.main_oeuvre), euros(l.debourse)]
            for j, v in enumerate(vals):
                it = _item(v, droite=j in (2, 4, 7, 8, 9, 10, 11), couleur="#A33B2B" if l.manquant else None)
                t.setItem(i, j, it)
        for loc in ch.locations:
            i = t.rowCount()
            t.insertRow(i)
            vals = ["Locations", loc.nom, fr(loc.jours, 1), "j", "", "", "", euros(loc.prix_jour), "", "", "", euros(loc.total)]
            for j, v in enumerate(vals):
                t.setItem(i, j, _item(v, droite=j in (2, 7, 11), fond=C["surface2"]))
        t.resizeRowsToContents()


class VuePlanning(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)
        self.titre = QLabel()
        self.titre.setStyleSheet("font-size:15px;font-weight:700")
        lay.addWidget(self.titre)
        split = QSplitter(Qt.Vertical)
        self.sc = QGraphicsScene(self)
        self.gv = QGraphicsView(self.sc)
        self.gv.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        self.gv.setBackgroundBrush(QColor(C["surface"]))
        split.addWidget(self.gv)
        self.t = _table(["Lot", "Heures", "Jours", "Du jour", "Au jour"], etirer=(0,))
        split.addWidget(self.t)
        lay.addWidget(split, 1)

    def remplir(self, ch: Chiffrage):
        self.titre.setText(f"Durée estimée : {fr(ch.jours, 1)} jours ouvrés · équipe de {ch.effectif} · {fr(ch.heures, 0)} heures")
        sc = self.sc
        sc.clear()
        pxj = 90.0
        hl = 30
        f = QFont()
        f.setPixelSize(12)
        for j in range(int(ch.jours + 1.5)):
            x = 170 + j * pxj
            sc.addLine(x, 0, x, len(ch.planning) * hl + 10, QPen(QColor(C["ligne"]), 1))
            t = sc.addSimpleText(f"J{j + 1}", f)
            t.setPos(x + pxj / 2 - 8, -22)
            t.setBrush(QColor(C["gris"]))
        for i, ph in enumerate(ch.planning):
            y = i * hl + 4
            t = sc.addSimpleText(ph.lot, f)
            t.setPos(0, y + 3)
            sc.addRect(QRectF(170 + ph.debut * pxj, y, ph.jours * pxj, hl - 8), QPen(Qt.NoPen), QBrush(QColor(C["accent"])))
            t2 = sc.addSimpleText(f"{fr(ph.jours, 1)} j", f)
            t2.setBrush(QColor("white"))
            t2.setPos(174 + ph.debut * pxj, y + 3)
        sc.setSceneRect(sc.itemsBoundingRect().adjusted(-10, -10, 10, 10))
        t = self.t
        t.setRowCount(0)
        for ph in ch.planning:
            i = t.rowCount()
            t.insertRow(i)
            for j, v in enumerate([ph.lot, fr(ph.heures, 1), fr(ph.jours, 1), fr(ph.debut + 1, 1), fr(ph.fin, 1)]):
                t.setItem(i, j, _item(v, droite=j > 0))


class VueComparatif(QWidget):
    choisir = Signal(str)
    calculer = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)
        h = QHBoxLayout()
        lab = QLabel("Toutes les filières possibles pour ce projet, calculées avec les mêmes paramètres et vos prix, "
                     "de la moins chère à la plus chère.")
        lab.setWordWrap(True)
        h.addWidget(lab, 1)
        b = QPushButton("Recalculer")
        b.clicked.connect(self.calculer)
        h.addWidget(b)
        self.b_choisir = QPushButton("Utiliser la filière sélectionnée")
        self.b_choisir.setObjectName("secondaire")
        self.b_choisir.clicked.connect(self._choisir)
        h.addWidget(self.b_choisir)
        lay.addLayout(h)
        self.t = _table(["Filière", "Modèle", "Surface de traitement", "Emprise", "Granulats", "Déblais", "Postes de relevage",
                         "Durée", "Prix de vente HT", "Points bloquants"], etirer=(0,))
        self.t.doubleClicked.connect(self._choisir)
        lay.addWidget(self.t, 1)
        self.cles = []

    def remplir(self, lignes, cle_courante):
        t = self.t
        t.setRowCount(0)
        self.cles = []
        moins_cher = min((l.prix_ht for l in lignes if not l.erreurs), default=None)
        for l in lignes:
            i = t.rowCount()
            t.insertRow(i)
            self.cles.append(l.cle)
            fond = C["accent_clair"] if l.cle == cle_courante else None
            vals = [l.nom, f"{l.modele} EH", f"{fr(l.surface_traitement, 1)} m²", f"{fr(l.emprise, 0)} m²",
                    f"{fr(l.granulats_t, 1)} t", f"{fr(l.deblais_m3, 1)} m³", str(l.postes), f"{fr(l.jours, 1)} j",
                    euros(l.prix_ht), str(l.erreurs) if l.erreurs else "—"]
            for j, v in enumerate(vals):
                it = _item(v, droite=j > 0, gras=(j == 8 and l.prix_ht == moins_cher),
                           couleur="#A33B2B" if (j == 9 and l.erreurs) else None, fond=fond)
                t.setItem(i, j, it)

    def _choisir(self, *_):
        i = self.t.currentRow()
        if 0 <= i < len(self.cles):
            self.choisir.emit(self.cles[i])

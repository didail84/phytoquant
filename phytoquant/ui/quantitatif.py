"""Tableau du quantitatif."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QBrush
from PySide6.QtWidgets import QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView

from ..engine.calcul import Resultat, fr, LIBELLE_ORIGINE
from .style import C, ORIGINE_COULEURS


class TableQuantitatif(QTableWidget):
    ENTETES = ["Désignation", "Spécification", "Quantité", "Unité", "Origine"]

    def __init__(self, parent=None):
        super().__init__(0, 5, parent)
        self.setHorizontalHeaderLabels(self.ENTETES)
        self.verticalHeader().setVisible(False)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setAlternatingRowColors(False)
        self.setShowGrid(False)
        self.setWordWrap(True)
        h = self.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.Stretch)
        h.setSectionResizeMode(1, QHeaderView.Stretch)
        for i in (2, 3, 4):
            h.setSectionResizeMode(i, QHeaderView.ResizeToContents)

    def remplir(self, r: Resultat):
        self.setRowCount(0)
        fsec = QFont()
        fsec.setBold(True)
        fsec.setPointSize(fsec.pointSize() + 1)
        for titre, lignes in r.sections:
            i = self.rowCount()
            self.insertRow(i)
            it = QTableWidgetItem(titre.upper())
            it.setFont(fsec)
            it.setForeground(QColor(C["accent"]))
            it.setBackground(QColor(C["surface2"]))
            self.setItem(i, 0, it)
            self.setSpan(i, 0, 1, 5)
            for l in lignes:
                i = self.rowCount()
                self.insertRow(i)
                self.setItem(i, 0, QTableWidgetItem(l.designation))
                sp = QTableWidgetItem(l.specification)
                sp.setForeground(QColor(C["gris"]))
                self.setItem(i, 1, sp)
                q = QTableWidgetItem(fr(l.quantite, l.decimales))
                q.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                fm = QFont("Menlo")
                fm.setStyleHint(QFont.Monospace)
                q.setFont(fm)
                self.setItem(i, 2, q)
                u = QTableWidgetItem(l.unite)
                u.setForeground(QColor(C["gris"]))
                self.setItem(i, 3, u)
                o = QTableWidgetItem(LIBELLE_ORIGINE[l.origine].upper())
                t, f = ORIGINE_COULEURS[l.origine]
                o.setForeground(QColor(t))
                o.setBackground(QColor(f))
                fo = QFont()
                fo.setBold(True)
                fo.setPointSize(max(8, fo.pointSize() - 2))
                o.setFont(fo)
                o.setTextAlignment(Qt.AlignCenter)
                self.setItem(i, 4, o)
        self.resizeRowsToContents()

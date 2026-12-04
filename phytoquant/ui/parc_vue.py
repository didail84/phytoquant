"""Page Parc des installations : fiches, interventions, contrats d'entretien, échéances, import / export Excel."""
from __future__ import annotations

import datetime as dt
import json

from PySide6.QtCore import Qt, Signal, QDate
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem, QHeaderView, QLabel,
                               QPushButton, QLineEdit, QSplitter, QFormLayout, QComboBox, QSpinBox, QDateEdit, QTextEdit,
                               QGroupBox, QCheckBox, QDoubleSpinBox, QMessageBox, QFileDialog, QDialog, QDialogButtonBox,
                               QAbstractItemView, QTabWidget)

from ..engine.calcul import FILIERES, fr
from ..engine.parc import Parc, TYPES_INTERVENTION
from ..engine import reglages as REG
from .style import C


def _t(entetes, etirer):
    t = QTableWidget(0, len(entetes))
    t.setHorizontalHeaderLabels(entetes)
    t.verticalHeader().setVisible(False)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setSelectionMode(QAbstractItemView.SingleSelection)
    t.setShowGrid(False)
    for i in range(len(entetes)):
        t.horizontalHeader().setSectionResizeMode(i, QHeaderView.Stretch if i in etirer else QHeaderView.ResizeToContents)
    return t


def _date(s):
    d = QDate.fromString(str(s or "")[:10], "yyyy-MM-dd")
    return d if d.isValid() else QDate.currentDate()


def _fr_date(s):
    try:
        return dt.date.fromisoformat(str(s)[:10]).strftime("%d/%m/%Y")
    except ValueError:
        return str(s or "")


class DialogueIntervention(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Nouvelle intervention")
        f = QFormLayout(self)
        self.date = QDateEdit(QDate.currentDate())
        self.date.setCalendarPopup(True)
        self.type = QComboBox()
        self.type.addItems(TYPES_INTERVENTION)
        self.desc = QTextEdit()
        self.desc.setFixedHeight(80)
        self.duree = QDoubleSpinBox()
        self.duree.setRange(0, 200)
        self.duree.setSuffix(" h")
        self.qui = QLineEdit()
        f.addRow("Date", self.date)
        f.addRow("Type", self.type)
        f.addRow("Description", self.desc)
        f.addRow("Durée", self.duree)
        f.addRow("Intervenant", self.qui)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)


class PageParc(QWidget):
    ouvrir_projet = Signal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.parc = Parc(REG.dossier_utilisateur() / "parc.sqlite")
        self.iid = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 16)
        t = QLabel("Parc des installations")
        t.setObjectName("titre")
        lay.addWidget(t)
        st = QLabel("Toutes vos installations réalisées, leurs interventions et contrats d'entretien, avec les prochaines échéances.")
        st.setObjectName("sousTitre")
        lay.addWidget(st)

        self.onglets = QTabWidget()
        lay.addWidget(self.onglets, 1)

        # --- échéances
        w = QWidget()
        v = QVBoxLayout(w)
        h = QHBoxLayout()
        h.addWidget(QLabel("Horizon :"))
        self.horizon = QSpinBox()
        self.horizon.setRange(7, 3650)
        self.horizon.setValue(120)
        self.horizon.setSuffix(" jours")
        self.horizon.valueChanged.connect(self.maj_echeances)
        h.addWidget(self.horizon)
        h.addStretch(1)
        v.addLayout(h)
        self.t_ech = _t(["Date", "Échéance", "Client", "Commune", "Détail"], (2, 4))
        self.t_ech.doubleClicked.connect(self._aller_echeance)
        v.addWidget(self.t_ech)
        self.onglets.addTab(w, "Échéances")

        # --- installations
        w = QWidget()
        v = QVBoxLayout(w)
        bar = QHBoxLayout()
        self.filtre = QLineEdit()
        self.filtre.setPlaceholderText("Rechercher un client, une commune, une filière…")
        self.filtre.textChanged.connect(self.maj_liste)
        bar.addWidget(self.filtre, 1)
        for lib, f, sec in [("Nouvelle installation", self.nouvelle, False), ("Supprimer", self.supprimer, True),
                            ("Importer Excel…", self.importer, True), ("Exporter Excel…", self.exporter, True)]:
            b = QPushButton(lib)
            if sec:
                b.setObjectName("secondaire")
            b.clicked.connect(f)
            bar.addWidget(b)
        v.addLayout(bar)
        split = QSplitter()
        self.t_ins = _t(["Client", "Commune", "Filière", "EH", "Mise en service", "Contrat"], (0, 2))
        self.t_ins.itemSelectionChanged.connect(self._selection)
        split.addWidget(self.t_ins)

        fiche = QWidget()
        fv = QVBoxLayout(fiche)
        g = QGroupBox("FICHE")
        f = QFormLayout(g)
        self.ch = {}
        for k, lib in [("client", "Client"), ("adresse", "Adresse"), ("commune", "Commune"), ("telephone", "Téléphone"),
                       ("email", "E-mail"), ("reference", "Référence")]:
            self.ch[k] = QLineEdit()
            f.addRow(lib, self.ch[k])
        self.filiere = QComboBox()
        for k, F in FILIERES.items():
            self.filiere.addItem(F["nom"], k)
        self.filiere.addItem("Autre", "autre")
        f.addRow("Filière", self.filiere)
        self.eh = QSpinBox()
        self.eh.setRange(1, 5000)
        f.addRow("EH", self.eh)
        self.mes = QDateEdit()
        self.mes.setCalendarPopup(True)
        f.addRow("Mise en service", self.mes)
        self.notes = QTextEdit()
        self.notes.setFixedHeight(60)
        f.addRow("Notes", self.notes)
        fv.addWidget(g)
        g = QGroupBox("CONTRAT D'ENTRETIEN")
        f = QFormLayout(g)
        self.c_actif = QCheckBox("Contrat actif")
        f.addRow(self.c_actif)
        self.c_per = QSpinBox()
        self.c_per.setRange(1, 60)
        self.c_per.setSuffix(" mois")
        self.c_per.setValue(12)
        f.addRow("Périodicité", self.c_per)
        self.c_prix = QDoubleSpinBox()
        self.c_prix.setRange(0, 100000)
        self.c_prix.setSuffix(" € HT / an")
        f.addRow("Prix", self.c_prix)
        self.c_debut = QDateEdit()
        self.c_debut.setCalendarPopup(True)
        f.addRow("Début", self.c_debut)
        self.c_contenu = QLineEdit()
        f.addRow("Contenu", self.c_contenu)
        fv.addWidget(g)
        hb = QHBoxLayout()
        b = QPushButton("Enregistrer la fiche")
        b.clicked.connect(self.enregistrer)
        hb.addWidget(b)
        self.b_projet = QPushButton("Ouvrir le projet d'origine")
        self.b_projet.setObjectName("secondaire")
        self.b_projet.clicked.connect(self._ouvrir_projet)
        hb.addWidget(self.b_projet)
        fv.addLayout(hb)
        g = QGroupBox("INTERVENTIONS")
        gv = QVBoxLayout(g)
        self.t_int = _t(["Date", "Type", "Description", "Durée", "Intervenant"], (2,))
        gv.addWidget(self.t_int)
        hb = QHBoxLayout()
        b = QPushButton("Ajouter une intervention")
        b.clicked.connect(self.ajouter_intervention)
        hb.addWidget(b)
        b = QPushButton("Supprimer l'intervention")
        b.setObjectName("secondaire")
        b.clicked.connect(self.supprimer_intervention)
        hb.addWidget(b)
        gv.addLayout(hb)
        fv.addWidget(g, 1)
        split.addWidget(fiche)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        v.addWidget(split, 1)
        self.onglets.addTab(w, "Installations")
        self.maj_liste()
        self.maj_echeances()
        self._vider()

    # ---------------------------------------------------------------- listes
    def maj_liste(self, *_):
        t = self.t_ins
        t.blockSignals(True)
        t.setRowCount(0)
        self._ids = []
        for ins in self.parc.installations(self.filtre.text().strip()):
            i = t.rowCount()
            t.insertRow(i)
            self._ids.append(ins["id"])
            c = self.parc.contrat(ins["id"])
            fil = FILIERES.get(ins["filiere"] or "", {}).get("nom", ins["filiere"] or "")
            for j, v in enumerate([ins["client"], ins["commune"], fil, str(ins["eh"] or ""), _fr_date(ins["date_mes"]),
                                   "oui" if c and c["actif"] else "—"]):
                t.setItem(i, j, QTableWidgetItem(v or ""))
        t.blockSignals(False)
        self.onglets.setTabText(1, f"Installations ({len(self._ids)})")

    def maj_echeances(self, *_):
        t = self.t_ech
        t.setRowCount(0)
        self._ech = self.parc.echeances(self.horizon.value())
        retard = 0
        for e in self._ech:
            i = t.rowCount()
            t.insertRow(i)
            for j, v in enumerate([e.date.strftime("%d/%m/%Y"), e.type, e.client or "", e.commune or "", e.detail]):
                it = QTableWidgetItem(v)
                if e.en_retard:
                    it.setForeground(QColor("#A33B2B"))
                t.setItem(i, j, it)
            retard += e.en_retard
        self.onglets.setTabText(0, f"Échéances ({len(self._ech)}" + (f", {retard} en retard)" if retard else ")"))

    def _aller_echeance(self, idx):
        e = self._ech[idx.row()]
        self.onglets.setCurrentIndex(1)
        self.filtre.clear()
        if e.installation_id in self._ids:
            self.t_ins.selectRow(self._ids.index(e.installation_id))

    # ---------------------------------------------------------------- fiche
    def _vider(self):
        self.iid = None
        for w in self.ch.values():
            w.clear()
        self.eh.setValue(5)
        self.mes.setDate(QDate.currentDate())
        self.notes.clear()
        self.c_actif.setChecked(False)
        self.c_debut.setDate(QDate.currentDate())
        self.c_prix.setValue(0)
        self.c_contenu.clear()
        self.t_int.setRowCount(0)
        self.b_projet.setEnabled(False)

    def _selection(self):
        rows = self.t_ins.selectionModel().selectedRows()
        if not rows:
            return
        self.iid = self._ids[rows[0].row()]
        ins = self.parc.installation(self.iid)
        for k, w in self.ch.items():
            w.setText(ins[k] or "")
        self.filiere.setCurrentIndex(max(0, self.filiere.findData(ins["filiere"])))
        self.eh.setValue(int(ins["eh"] or 1))
        self.mes.setDate(_date(ins["date_mes"]))
        self.notes.setPlainText(ins["notes"] or "")
        c = self.parc.contrat(self.iid)
        self.c_actif.setChecked(bool(c and c["actif"]))
        self.c_per.setValue(int(c["periodicite_mois"]) if c else 12)
        self.c_prix.setValue(float(c["prix_annuel"]) if c else 0)
        self.c_debut.setDate(_date(c["date_debut"] if c else ins["date_mes"]))
        self.c_contenu.setText((c["contenu"] if c else "") or "")
        self.b_projet.setEnabled(bool(ins["projet_json"]))
        self._interventions()

    def _interventions(self):
        t = self.t_int
        t.setRowCount(0)
        self._xids = []
        if not self.iid:
            return
        for x in self.parc.interventions(self.iid):
            i = t.rowCount()
            t.insertRow(i)
            self._xids.append(x["id"])
            for j, v in enumerate([_fr_date(x["date"]), x["type"], x["description"] or "", fr(x["duree_h"] or 0, 1) + " h", x["intervenant"] or ""]):
                t.setItem(i, j, QTableWidgetItem(v))

    def nouvelle(self):
        self.t_ins.clearSelection()
        self._vider()
        self.onglets.setCurrentIndex(1)
        self.ch["client"].setFocus()

    def enregistrer(self):
        d = {k: w.text() for k, w in self.ch.items()}
        if not d["client"]:
            QMessageBox.information(self, "PhytoQuant", "Indiquez au moins le nom du client.")
            return
        d.update(filiere=self.filiere.currentData(), eh=self.eh.value(), date_mes=self.mes.date().toString("yyyy-MM-dd"),
                 notes=self.notes.toPlainText())
        ancien = self.parc.installation(self.iid) if self.iid else None
        d["projet_json"] = ancien["projet_json"] if ancien else None
        self.iid = self.parc.enregistrer(d, self.iid)
        self.parc.enregistrer_contrat(self.iid, self.c_actif.isChecked(), self.c_per.value(), self.c_prix.value(),
                                      self.c_debut.date().toString("yyyy-MM-dd"), self.c_contenu.text())
        iid = self.iid
        self.maj_liste()
        self.maj_echeances()
        if iid in self._ids:
            self.t_ins.selectRow(self._ids.index(iid))

    def supprimer(self):
        if not self.iid:
            return
        if QMessageBox.question(self, "PhytoQuant", "Supprimer cette installation et ses interventions ?") == QMessageBox.Yes:
            self.parc.supprimer(self.iid)
            self._vider()
            self.maj_liste()
            self.maj_echeances()

    def ajouter_intervention(self):
        if not self.iid:
            QMessageBox.information(self, "PhytoQuant", "Sélectionnez ou enregistrez d'abord une installation.")
            return
        d = DialogueIntervention(self)
        if d.exec():
            self.parc.ajouter_intervention(self.iid, d.date.date().toString("yyyy-MM-dd"), d.type.currentText(),
                                           d.desc.toPlainText(), d.duree.value(), d.qui.text())
            self._interventions()
            self.maj_echeances()

    def supprimer_intervention(self):
        i = self.t_int.currentRow()
        if 0 <= i < len(self._xids):
            self.parc.supprimer_intervention(self._xids[i])
            self._interventions()
            self.maj_echeances()

    def ajouter_projet(self, params: dict, date_mes: str):
        iid = self.parc.depuis_projet(params, date_mes)
        self.maj_liste()
        self.maj_echeances()
        self.onglets.setCurrentIndex(1)
        if iid in self._ids:
            self.t_ins.selectRow(self._ids.index(iid))

    def _ouvrir_projet(self):
        ins = self.parc.installation(self.iid) if self.iid else None
        if ins and ins["projet_json"]:
            self.ouvrir_projet.emit(json.loads(ins["projet_json"]))

    # ---------------------------------------------------------------- Excel
    COLS = [("client", "Client"), ("adresse", "Adresse"), ("commune", "Commune"), ("telephone", "Téléphone"),
            ("email", "E-mail"), ("filiere", "Filière"), ("eh", "EH"), ("date_mes", "Mise en service"),
            ("reference", "Référence"), ("notes", "Notes")]

    def exporter(self):
        chemin, _ = QFileDialog.getSaveFileName(self, "Exporter le parc", "Parc_installations.xlsx", "Excel (*.xlsx)")
        if not chemin:
            return
        from openpyxl import Workbook
        from openpyxl.styles import Font
        wb = Workbook()
        ws = wb.active
        ws.title = "Installations"
        for j, (_, lib) in enumerate(self.COLS + [("contrat", "Contrat")], 1):
            ws.cell(1, j, lib).font = Font(bold=True)
        for i, ins in enumerate(self.parc.installations(), 2):
            for j, (k, _) in enumerate(self.COLS, 1):
                ws.cell(i, j, ins[k])
            c = self.parc.contrat(ins["id"])
            ws.cell(i, len(self.COLS) + 1, "oui" if c and c["actif"] else "")
        ws2 = wb.create_sheet("Échéances")
        for j, lib in enumerate(["Date", "Échéance", "Client", "Commune", "Détail"], 1):
            ws2.cell(1, j, lib).font = Font(bold=True)
        for i, e in enumerate(self.parc.echeances(3650), 2):
            for j, v in enumerate([e.date, e.type, e.client, e.commune, e.detail], 1):
                ws2.cell(i, j, v)
        wb.save(chemin if chemin.endswith(".xlsx") else chemin + ".xlsx")

    def importer(self):
        chemin, _ = QFileDialog.getOpenFileName(self, "Importer des installations", "", "Excel (*.xlsx)")
        if not chemin:
            return
        from openpyxl import load_workbook
        try:
            ws = load_workbook(chemin, data_only=True).active
            ent = [str(c.value or "").strip().lower() for c in ws[1]]
            idx = {}
            for k, lib in self.COLS:
                for cand in (lib.lower(), k):
                    if cand in ent:
                        idx[k] = ent.index(cand)
            if "client" not in idx:
                raise ValueError("colonne « Client » introuvable (exportez d'abord pour avoir le modèle)")
            noms = {F["nom"].lower(): k for k, F in FILIERES.items()}
            n = 0
            for row in ws.iter_rows(min_row=2, values_only=True):
                if not row[idx["client"]]:
                    continue
                d = {k: (row[j] if j < len(row) else None) for k, j in idx.items()}
                if isinstance(d.get("date_mes"), (dt.date, dt.datetime)):
                    d["date_mes"] = d["date_mes"].strftime("%Y-%m-%d")
                f = str(d.get("filiere") or "").strip()
                d["filiere"] = f if f in FILIERES else noms.get(f.lower(), f)
                d = {k: (str(v) if v is not None and k != "eh" else v) for k, v in d.items()}
                self.parc.enregistrer(d)
                n += 1
            self.maj_liste()
            self.maj_echeances()
            QMessageBox.information(self, "PhytoQuant", f"{n} installations importées.")
        except Exception as ex:
            QMessageBox.warning(self, "PhytoQuant", f"Import impossible : {ex}")

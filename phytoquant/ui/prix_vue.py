"""Page Bibliothèque de prix (éditable) et page Réglages."""
from __future__ import annotations

import copy

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem, QHeaderView,
                               QPushButton, QLabel, QLineEdit, QFileDialog, QMessageBox, QFormLayout, QGroupBox,
                               QDoubleSpinBox, QSpinBox, QScrollArea, QAbstractSpinBox)

from ..engine import reglages as REG
from ..engine.calcul import fr

COLS = [("code", "Code", str), ("designation", "Désignation", str), ("unite", "Unité", str), ("fournisseur", "Fournisseur", str),
        ("prix_achat", "Prix achat HT", float), ("conditionnement", "Conditionnement (qté)", float),
        ("libelle_cond", "Libellé conditionnement", str), ("temps_mo", "Temps MO (h/unité)", float),
        ("materiel", "Matériel (€/unité)", float), ("lot", "Lot", str), ("ref_everwin", "Réf. Everwin", str)]


class PagePrix(QWidget):
    modifie = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 16)
        t = QLabel("Bibliothèque de prix")
        t.setObjectName("titre")
        lay.addWidget(t)
        aide = QLabel("Vos prix d'achat HT, conditionnements et temps de pose. Les prix livrés avec le logiciel sont des "
                      "exemples : remplacez-les par vos tarifs. Le code relie chaque article aux lignes du quantitatif.")
        aide.setWordWrap(True)
        aide.setObjectName("sousTitre")
        lay.addWidget(aide)
        bar = QHBoxLayout()
        self.filtre = QLineEdit()
        self.filtre.setPlaceholderText("Rechercher un article ou un fournisseur…")
        self.filtre.textChanged.connect(self._filtrer)
        bar.addWidget(self.filtre, 1)
        for lib, f, sec in [("Ajouter un article", self.ajouter, False), ("Supprimer", self.supprimer, True),
                            ("Importer Excel…", self.importer, True), ("Exporter Excel…", self.exporter, True),
                            ("Revenir aux exemples", self.exemples, True), ("Enregistrer", self.enregistrer, False)]:
            b = QPushButton(lib)
            if sec:
                b.setObjectName("secondaire")
            b.clicked.connect(f)
            bar.addWidget(b)
        lay.addLayout(bar)
        self.t = QTableWidget(0, len(COLS) + 1)
        self.t.setHorizontalHeaderLabels([c[1] for c in COLS] + ["Prix lissé (calcul)"])
        self._hist = {}
        self.t.verticalHeader().setVisible(False)
        h = self.t.horizontalHeader()
        for i in range(len(COLS) + 1):
            h.setSectionResizeMode(i, QHeaderView.Stretch if i == 1 else QHeaderView.ResizeToContents)
        self.t.itemChanged.connect(lambda *_: self._sale())
        lay.addWidget(self.t, 1)
        self.etat = QLabel()
        self.etat.setObjectName("sousTitre")
        lay.addWidget(self.etat)
        self._modif = False
        self.charger(REG.charger_prix())

    def _sale(self):
        self._modif = True
        self.etat.setText("Modifications non enregistrées.")

    def charger(self, articles):
        from ..engine.transport import prix_lisse
        self._reg_prix = REG.charger_reglages().get("prix", {})
        self._prix_lisse = prix_lisse
        self._hist = {a.get("code"): list(a.get("historique", [])) for a in articles}
        self._prix_enregistres = {a.get("code"): float(a.get("prix_achat") or 0) for a in REG.charger_prix()}
        self.t.blockSignals(True)
        self.t.setRowCount(0)
        for a in articles:
            self._ligne(a)
        self.t.blockSignals(False)
        self._modif = False
        self.etat.setText(f"{len(articles)} articles · fichier : {REG.dossier_utilisateur() / 'prix.json'}")

    def _ligne(self, a):
        i = self.t.rowCount()
        self.t.insertRow(i)
        for j, (k, _, typ) in enumerate(COLS):
            v = a.get(k, "")
            it = QTableWidgetItem(fr(v, 2).replace(" ", "") if typ is float and v != "" else str(v))
            if typ is float:
                it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.t.setItem(i, j, it)
        try:
            pl, txt = self._prix_lisse({**a, "historique": self._hist.get(a.get("code"), [])}, self._reg_prix)
            it = QTableWidgetItem(fr(pl, 2))
            it.setToolTip(txt)
        except Exception:
            it = QTableWidgetItem("—")
        it.setFlags(it.flags() & ~Qt.ItemIsEditable)
        it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
        it.setForeground(Qt.gray)
        self.t.setItem(i, len(COLS), it)

    def articles(self):
        out = []
        for i in range(self.t.rowCount()):
            a = {}
            for j, (k, _, typ) in enumerate(COLS):
                it = self.t.item(i, j)
                txt = it.text().strip() if it else ""
                if typ is float:
                    try:
                        a[k] = float(txt.replace(" ", "").replace(",", ".") or 0)
                    except ValueError:
                        a[k] = 0.0
                else:
                    a[k] = txt
            if a["code"]:
                a["historique"] = list(self._hist.get(a["code"], []))
                out.append(a)
        return out

    def _filtrer(self, txt):
        txt = txt.lower()
        for i in range(self.t.rowCount()):
            ligne = " ".join((self.t.item(i, j).text() if self.t.item(i, j) else "") for j in range(len(COLS))).lower()
            self.t.setRowHidden(i, bool(txt) and txt not in ligne)

    def ajouter(self):
        self._ligne({"code": "NOUVEAU", "designation": "Nouvel article", "unite": "u", "prix_achat": 0, "conditionnement": 1,
                     "temps_mo": 0, "materiel": 0})
        self.t.scrollToBottom()
        self._sale()

    def supprimer(self):
        for i in sorted({ix.row() for ix in self.t.selectedIndexes()}, reverse=True):
            self.t.removeRow(i)
        self._sale()

    def exemples(self):
        if QMessageBox.question(self, "PhytoQuant", "Remplacer tous vos prix par les prix d'exemple ?") == QMessageBox.Yes:
            self.charger(REG.prix_exemple())
            self._sale()

    def enregistrer(self):
        arts = self.articles()
        codes = [a["code"] for a in arts]
        doublons = sorted({c for c in codes if codes.count(c) > 1})
        if doublons:
            QMessageBox.warning(self, "PhytoQuant", "Codes en double : " + ", ".join(doublons))
            return
        import datetime as dt
        auj = dt.date.today().isoformat()
        for a in arts:
            ancien = self._prix_enregistres.get(a["code"])
            if ancien is not None and abs(ancien - a["prix_achat"]) > 1e-9 and a["prix_achat"] > 0:
                h = a.setdefault("historique", [])
                if not h:
                    h.append({"date": "", "prix": ancien})
                h.append({"date": auj, "prix": a["prix_achat"]})
                self._hist[a["code"]] = h
        REG.enregistrer_prix(arts)
        self._prix_enregistres = {a["code"]: a["prix_achat"] for a in arts}
        self._modif = False
        self.etat.setText(f"Enregistré · {len(arts)} articles.")
        self.modifie.emit()

    def exporter(self):
        chemin, _ = QFileDialog.getSaveFileName(self, "Exporter les prix", "Prix_PhytoQuant.xlsx", "Excel (*.xlsx)")
        if not chemin:
            return
        from openpyxl import Workbook
        from openpyxl.styles import Font
        wb = Workbook()
        ws = wb.active
        ws.title = "Prix"
        for j, (_, lib, _) in enumerate(COLS, 1):
            ws.cell(1, j, lib).font = Font(bold=True)
        for i, a in enumerate(self.articles(), 2):
            for j, (k, _, _) in enumerate(COLS, 1):
                ws.cell(i, j, a.get(k))
        wb.save(chemin if chemin.endswith(".xlsx") else chemin + ".xlsx")

    def importer(self):
        chemin, _ = QFileDialog.getOpenFileName(self, "Importer des prix", "", "Excel (*.xlsx)")
        if not chemin:
            return
        from openpyxl import load_workbook
        try:
            ws = load_workbook(chemin, data_only=True).active
            entetes = [str(c.value or "").strip() for c in ws[1]]
            idx = {k: entetes.index(lib) for k, lib, _ in COLS if lib in entetes}
            if "code" not in idx:
                raise ValueError("colonne « Code » introuvable (exportez d'abord pour avoir le bon modèle)")
            actuels = {a["code"]: a for a in self.articles()}
            n = 0
            for row in ws.iter_rows(min_row=2, values_only=True):
                code = row[idx["code"]]
                if not code:
                    continue
                a = actuels.get(str(code), {"code": str(code)})
                for k, j in idx.items():
                    if row[j] is not None:
                        a[k] = row[j]
                actuels[str(code)] = a
                n += 1
            self.charger(list(actuels.values()))
            self._sale()
            self.etat.setText(f"{n} articles importés — pensez à enregistrer.")
        except Exception as ex:
            QMessageBox.warning(self, "PhytoQuant", f"Import impossible : {ex}")


class PageReglages(QWidget):
    modifie = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.r = REG.charger_reglages()
        out = QVBoxLayout(self)
        out.setContentsMargins(16, 16, 16, 16)
        t = QLabel("Réglages")
        t.setObjectName("titre")
        out.addWidget(t)
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        inner = QWidget()
        lay = QHBoxLayout(inner)
        sa.setWidget(inner)
        out.addWidget(sa, 1)
        col1, col2, col3 = QVBoxLayout(), QVBoxLayout(), QVBoxLayout()
        lay.addLayout(col1, 1)
        lay.addLayout(col2, 1)
        lay.addLayout(col3, 1)
        self.col1, self.col2, self.col3 = col1, col2, col3

        g = QGroupBox("EN-TÊTE DES DEVIS ET DOCUMENTS")
        f = QFormLayout(g)
        self.ent = {}
        for k, lib in [("nom", "Entreprise"), ("secteur", "Secteur / service"), ("adresse", "Adresse"), ("cp_ville", "Code postal et ville"),
                       ("telephone", "Téléphone"), ("email", "E-mail"), ("siret", "SIRET")]:
            w = QLineEdit(self.r["entreprise"].get(k, ""))
            self.ent[k] = w
            f.addRow(lib, w)
        self.logo = QLineEdit(self.r["entreprise"].get("logo", ""))
        self.logo.setReadOnly(True)
        bl = QPushButton("Choisir le logo…")
        bl.setObjectName("secondaire")
        bl.clicked.connect(self._logo)
        f.addRow("Logo", self.logo)
        f.addRow("", bl)
        col1.addWidget(g)

        g = QGroupBox("CHIFFRAGE")
        f = QFormLayout(g)
        self.ch = {}
        for k, lib, mn, mx, pas, suf in [("taux_horaire", "Taux horaire main-d'œuvre", 0, 500, 1, " €/h"), ("effectif", "Effectif de l'équipe", 1, 20, 1, ""),
                                         ("heures_jour", "Heures par jour", 1, 12, 0.5, " h"), ("frais_generaux", "Frais généraux", 0, 100, 0.5, " %"),
                                         ("marge", "Marge", 0, 100, 0.5, " %"), ("tva", "TVA par défaut", 0, 30, 0.5, " %"),
                                         ("validite_jours", "Validité des devis", 1, 365, 1, " jours"), ("acompte", "Acompte", 0, 100, 5, " %")]:
            w = QSpinBox() if k in ("effectif", "validite_jours") else QDoubleSpinBox()
            w.setRange(mn, mx)
            w.setSingleStep(pas)
            w.setSuffix(suf)
            w.setButtonSymbols(QAbstractSpinBox.NoButtons)
            w.setValue(self.r["chiffrage"].get(k, 0))
            self.ch[k] = w
            f.addRow(lib, w)
        col1.addWidget(g)

        g = QGroupBox("ROULEAUX ET HYDRAULIQUE")
        f = QFormLayout(g)
        self.rou_e = QLineEdit(" ; ".join(fr(x) for x in self.r["rouleaux_epdm"]))
        self.rou_g = QLineEdit(" ; ".join(fr(x) for x in self.r["rouleaux_geotextile"]))
        f.addRow("Largeurs EPDM (m)", self.rou_e)
        f.addRow("Largeurs géotextile (m)", self.rou_g)
        self.rec_e = QDoubleSpinBox()
        self.rec_e.setRange(0, 1)
        self.rec_e.setSingleStep(0.05)
        self.rec_e.setValue(self.r["recouvrement_epdm"])
        f.addRow("Recouvrement EPDM (m)", self.rec_e)
        self.rec_g = QDoubleSpinBox()
        self.rec_g.setRange(0, 1)
        self.rec_g.setSingleStep(0.05)
        self.rec_g.setValue(self.r["recouvrement_geotextile"])
        f.addRow("Recouvrement géotextile (m)", self.rec_g)
        self.pdc = QDoubleSpinBox()
        self.pdc.setDecimals(3)
        self.pdc.setRange(0, 0.5)
        self.pdc.setSingleStep(0.005)
        self.pdc.setValue(self.r["pertes_charge_m_par_m"])
        f.addRow("Pertes de charge refoulement (m/m)", self.pdc)
        self.qp = QDoubleSpinBox()
        self.qp.setRange(1, 200)
        self.qp.setValue(self.r["debit_pompe_m3h"])
        f.addRow("Débit des pompes (m³/h)", self.qp)
        col1.addWidget(g)
        col1.addStretch(1)

        g = QGroupBox("ENGINS ET LOCATIONS")
        v = QVBoxLayout(g)
        aide = QLabel("Prix par jour et lots pendant lesquels l'engin est sur le chantier (séparés par ; ou * pour tout le chantier).")
        aide.setWordWrap(True)
        aide.setObjectName("sousTitre")
        v.addWidget(aide)
        self.eng = QTableWidget(0, 3)
        self.eng.setHorizontalHeaderLabels(["Engin", "€ / jour", "Lots"])
        self.eng.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.eng.verticalHeader().setVisible(False)
        for e in self.r["engins"]:
            self._eng(e)
        v.addWidget(self.eng)
        hb = QHBoxLayout()
        b = QPushButton("Ajouter")
        b.setObjectName("secondaire")
        b.clicked.connect(lambda: self._eng({"nom": "Nouvel engin", "prix_jour": 0, "lots": ["Terrassement"]}))
        hb.addWidget(b)
        b = QPushButton("Supprimer")
        b.setObjectName("secondaire")
        b.clicked.connect(lambda: self.eng.removeRow(self.eng.currentRow()))
        hb.addWidget(b)
        hb.addStretch(1)
        v.addLayout(hb)
        col2.addWidget(g)

        g = QGroupBox("DISTANCES RÉGLEMENTAIRES")
        v = QVBoxLayout(g)
        aide = QLabel("De : infiltration (épandage, filtre à sable, tertre) ou tout. Vers : habitation, limite, arbre ou captage.")
        aide.setWordWrap(True)
        aide.setObjectName("sousTitre")
        v.addWidget(aide)
        self.dist = QTableWidget(0, 4)
        self.dist.setHorizontalHeaderLabels(["De", "Vers", "Minimum (m)", "Règle"])
        self.dist.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.dist.verticalHeader().setVisible(False)
        for d in self.r["distances"]:
            i = self.dist.rowCount()
            self.dist.insertRow(i)
            for j, k in enumerate(["de", "a", "min", "texte"]):
                self.dist.setItem(i, j, QTableWidgetItem(fr(d[k], 1) if k == "min" else str(d[k])))
        v.addWidget(self.dist)
        col2.addWidget(g)
        col2.addStretch(1)

        b = QPushButton("Enregistrer les réglages")
        b.clicked.connect(self.enregistrer)
        hb = QHBoxLayout()
        hb.addStretch(1)
        self.etat = QLabel(f"Fichier : {REG.dossier_utilisateur() / 'reglages.json'}")
        self.etat.setObjectName("sousTitre")
        hb.addWidget(self.etat)
        hb.addWidget(b)
        out.addLayout(hb)

    def _eng(self, e):
        i = self.eng.rowCount()
        self.eng.insertRow(i)
        self.eng.setItem(i, 0, QTableWidgetItem(e["nom"]))
        self.eng.setItem(i, 1, QTableWidgetItem(fr(e["prix_jour"], 2)))
        self.eng.setItem(i, 2, QTableWidgetItem(" ; ".join(e["lots"])))

    def _logo(self):
        chemin, _ = QFileDialog.getOpenFileName(self, "Logo", "", "Images (*.png *.jpg *.jpeg)")
        if chemin:
            self.logo.setText(chemin)

    @staticmethod
    def _nombres(txt):
        out = []
        for x in txt.replace(";", " ").split():
            try:
                out.append(float(x.replace(",", ".")))
            except ValueError:
                pass
        return out

    def reglages(self) -> dict:
        return self.r

    def _completer(self, r: dict) -> None:
        """Point d'extension : réglages ajoutés par les versions suivantes."""

    def enregistrer(self):
        r = copy.deepcopy(self.r)
        for k, w in self.ent.items():
            r["entreprise"][k] = w.text()
        r["entreprise"]["logo"] = self.logo.text()
        for k, w in self.ch.items():
            r["chiffrage"][k] = w.value()
        r["rouleaux_epdm"] = self._nombres(self.rou_e.text()) or r["rouleaux_epdm"]
        r["rouleaux_geotextile"] = self._nombres(self.rou_g.text()) or r["rouleaux_geotextile"]
        r["recouvrement_epdm"] = self.rec_e.value()
        r["recouvrement_geotextile"] = self.rec_g.value()
        r["pertes_charge_m_par_m"] = self.pdc.value()
        r["debit_pompe_m3h"] = self.qp.value()
        eng = []
        for i in range(self.eng.rowCount()):
            nom = self.eng.item(i, 0).text() if self.eng.item(i, 0) else ""
            if not nom:
                continue
            try:
                pj = float((self.eng.item(i, 1).text() or "0").replace(" ", "").replace(",", "."))
            except ValueError:
                pj = 0.0
            lots = [x.strip() for x in (self.eng.item(i, 2).text() if self.eng.item(i, 2) else "*").split(";") if x.strip()]
            eng.append({"nom": nom, "prix_jour": pj, "lots": lots or ["*"]})
        r["engins"] = eng
        dist = []
        for i in range(self.dist.rowCount()):
            try:
                dist.append({"de": self.dist.item(i, 0).text().strip(), "a": self.dist.item(i, 1).text().strip(),
                             "min": float(self.dist.item(i, 2).text().replace(",", ".")), "texte": self.dist.item(i, 3).text()})
            except (AttributeError, ValueError):
                pass
        r["distances"] = dist
        self._completer(r)
        REG.enregistrer_reglages(r)
        self.r = r
        self.etat.setText("Réglages enregistrés.")
        self.modifie.emit()

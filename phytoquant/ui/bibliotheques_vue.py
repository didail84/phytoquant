"""Bibliothèques : ouvrages composés, fournisseurs et offres de prix, filières personnalisées et catalogue des agréments."""
from __future__ import annotations

import copy
import datetime as dt
import json

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem, QHeaderView, QPushButton,
                               QLabel, QLineEdit, QSplitter, QListWidget, QListWidgetItem, QFormLayout, QComboBox,
                               QDoubleSpinBox, QMessageBox, QTabWidget, QPlainTextEdit, QFileDialog, QInputDialog,
                               QAbstractItemView, QGroupBox, QCheckBox, QAbstractSpinBox)

from ..engine import reglages as REG
from ..engine.calcul import FILIERES, FILIERES_STANDARD, recharger_filieres, calculer, Parametres, fr
from .prix_vue import PagePrix
from .dialogues import DialogueAdresse


def _num(txt, d=0.0):
    try:
        return float(str(txt).replace(" ", "").replace(",", ".")) if str(txt).strip() else d
    except ValueError:
        return d


# ============================================================================ ouvrages composés
class EditeurOuvrages(QWidget):
    modifie = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.ouvrages = REG.charger_ouvrages()
        lay = QVBoxLayout(self)
        aide = QLabel("Un ouvrage composé regroupe plusieurs articles (quantité par unité d'ouvrage) et une main-d'œuvre propre. "
                      "Ajoutez-les aux projets dans l'onglet « Ouvrages » de la page Projet.")
        aide.setWordWrap(True)
        aide.setObjectName("sousTitre")
        lay.addWidget(aide)
        split = QSplitter()
        g = QWidget()
        v = QVBoxLayout(g)
        v.setContentsMargins(0, 0, 0, 0)
        self.liste = QListWidget()
        self.liste.currentRowChanged.connect(self._afficher)
        v.addWidget(self.liste)
        hb = QHBoxLayout()
        for lib, f in [("Nouveau", self._nouveau), ("Dupliquer", self._dupliquer), ("Supprimer", self._supprimer)]:
            b = QPushButton(lib)
            b.setObjectName("secondaire")
            b.clicked.connect(f)
            hb.addWidget(b)
        v.addLayout(hb)
        split.addWidget(g)
        d = QWidget()
        f = QFormLayout(d)
        self.code = QLineEdit()
        self.des = QLineEdit()
        self.unite = QLineEdit()
        self.lot = QLineEdit()
        self.mo = QDoubleSpinBox()
        self.mo.setDecimals(3)
        self.mo.setRange(0, 1000)
        self.mo.setSuffix(" h / unité")
        self.mo.setButtonSymbols(QAbstractSpinBox.NoButtons)
        f.addRow("Code", self.code)
        f.addRow("Désignation", self.des)
        f.addRow("Unité", self.unite)
        f.addRow("Lot du devis", self.lot)
        f.addRow("Main-d'œuvre propre", self.mo)
        self.comp = QTableWidget(0, 3)
        self.comp.setHorizontalHeaderLabels(["Code article", "Article", "Quantité par unité d'ouvrage"])
        self.comp.verticalHeader().setVisible(False)
        self.comp.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        f.addRow(self.comp)
        hb = QHBoxLayout()
        self.choix = QComboBox()
        hb.addWidget(self.choix, 1)
        b = QPushButton("Ajouter l'article")
        b.clicked.connect(self._ajout_comp)
        hb.addWidget(b)
        b = QPushButton("Retirer")
        b.setObjectName("secondaire")
        b.clicked.connect(lambda: self.comp.removeRow(self.comp.currentRow()))
        hb.addWidget(b)
        f.addRow(hb)
        b = QPushButton("Enregistrer la bibliothèque d'ouvrages")
        b.clicked.connect(self.enregistrer)
        f.addRow(b)
        self.etat = QLabel()
        self.etat.setObjectName("sousTitre")
        f.addRow(self.etat)
        split.addWidget(d)
        split.setStretchFactor(1, 2)
        lay.addWidget(split, 1)
        self._courant = -1
        self.rafraichir_articles()
        self._liste()

    def rafraichir_articles(self):
        self.articles = {a["code"]: a for a in REG.charger_prix()}
        self.choix.clear()
        for c, a in sorted(self.articles.items()):
            self.choix.addItem(f"{c} — {a['designation']}", c)

    def _liste(self):
        self.liste.blockSignals(True)
        self.liste.clear()
        for o in self.ouvrages:
            self.liste.addItem(f"{o['designation']} ({o.get('unite', '')})")
        self.liste.blockSignals(False)
        if self.ouvrages:
            self.liste.setCurrentRow(max(0, min(self._courant, len(self.ouvrages) - 1)))

    def _lire(self):
        i = self._courant
        if not (0 <= i < len(self.ouvrages)):
            return
        comps = []
        for r in range(self.comp.rowCount()):
            code = self.comp.item(r, 0).text().strip() if self.comp.item(r, 0) else ""
            q = _num(self.comp.item(r, 2).text() if self.comp.item(r, 2) else 0)
            if code:
                comps.append({"code": code, "quantite": q})
        self.ouvrages[i].update(code=self.code.text().strip() or f"OUV_{i + 1}", designation=self.des.text().strip() or "Ouvrage",
                                unite=self.unite.text().strip() or "u", lot=self.lot.text().strip() or "Ouvrages complémentaires",
                                temps_mo=self.mo.value(), composants=comps)

    def _afficher(self, i):
        if self._courant >= 0:
            self._lire()
        self._courant = i
        if not (0 <= i < len(self.ouvrages)):
            return
        o = self.ouvrages[i]
        self.code.setText(o.get("code", ""))
        self.des.setText(o.get("designation", ""))
        self.unite.setText(o.get("unite", ""))
        self.lot.setText(o.get("lot", ""))
        self.mo.setValue(float(o.get("temps_mo") or 0))
        self.comp.setRowCount(0)
        for c in o.get("composants", []):
            self._ligne_comp(c["code"], c.get("quantite", 0))

    def _ligne_comp(self, code, q):
        r = self.comp.rowCount()
        self.comp.insertRow(r)
        self.comp.setItem(r, 0, QTableWidgetItem(code))
        a = QTableWidgetItem(self.articles.get(code, {}).get("designation", "article absent de la bibliothèque de prix"))
        a.setFlags(a.flags() & ~Qt.ItemIsEditable)
        self.comp.setItem(r, 1, a)
        self.comp.setItem(r, 2, QTableWidgetItem(fr(q, 3)))

    def _ajout_comp(self):
        if self.choix.currentData():
            self._ligne_comp(self.choix.currentData(), 1)

    def _nouveau(self):
        self._lire()
        self.ouvrages.append({"code": f"OUV_{len(self.ouvrages) + 1}", "designation": "Nouvel ouvrage", "unite": "u",
                              "lot": "Ouvrages complémentaires", "temps_mo": 0, "composants": []})
        self._courant = len(self.ouvrages) - 1
        self._liste()

    def _dupliquer(self):
        self._lire()
        if 0 <= self._courant < len(self.ouvrages):
            o = copy.deepcopy(self.ouvrages[self._courant])
            o["code"] += "_2"
            o["designation"] += " (copie)"
            self.ouvrages.append(o)
            self._courant = len(self.ouvrages) - 1
            self._liste()

    def _supprimer(self):
        if 0 <= self._courant < len(self.ouvrages):
            self.ouvrages.pop(self._courant)
            self._courant = -1
            self._liste()

    def enregistrer(self):
        self._lire()
        codes = [o["code"] for o in self.ouvrages]
        doublons = sorted({c for c in codes if codes.count(c) > 1})
        if doublons:
            QMessageBox.warning(self, "PhytoQuant", "Codes d'ouvrage en double : " + ", ".join(doublons))
            return
        REG.enregistrer_ouvrages(self.ouvrages)
        self.etat.setText(f"Enregistré · {len(self.ouvrages)} ouvrages.")
        self._liste()
        self.modifie.emit()


# ============================================================================ fournisseurs et offres
FCOLS = [("nom", "Fournisseur"), ("categorie", "Catégorie"), ("adresse", "Adresse"), ("commune", "Commune"),
         ("lat", "Latitude"), ("lon", "Longitude"), ("transport_inclus", "Livraison comprise (oui/non)")]
OCOLS = [("code", "Code article"), ("fournisseur", "Fournisseur"), ("prix", "Prix HT"), ("date", "Date de l'offre")]


class EditeurFournisseurs(QWidget):
    modifie = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.d = REG.charger_fournisseurs()
        lay = QVBoxLayout(self)
        aide = QLabel("Localisez vos fournisseurs pour calculer le transport des granulats. Les offres permettent de comparer plusieurs "
                      "fournisseurs pour un même article : le moins cher rendu chantier (prix + transport) est retenu.")
        aide.setWordWrap(True)
        aide.setObjectName("sousTitre")
        lay.addWidget(aide)
        g = QGroupBox("FOURNISSEURS")
        v = QVBoxLayout(g)
        self.tf = self._table(FCOLS)
        v.addWidget(self.tf)
        hb = QHBoxLayout()
        for lib, f, sec in [("Ajouter", lambda: self._ajout(self.tf, FCOLS, {"nom": "Nouveau fournisseur"}), False),
                            ("Supprimer", lambda: self.tf.removeRow(self.tf.currentRow()), True),
                            ("Localiser l'adresse…", self._localiser, True)]:
            b = QPushButton(lib)
            if sec:
                b.setObjectName("secondaire")
            b.clicked.connect(f)
            hb.addWidget(b)
        hb.addStretch(1)
        v.addLayout(hb)
        lay.addWidget(g, 1)
        g = QGroupBox("OFFRES DE PRIX PAR FOURNISSEUR")
        v = QVBoxLayout(g)
        self.to = self._table(OCOLS)
        v.addWidget(self.to)
        hb = QHBoxLayout()
        b = QPushButton("Ajouter une offre")
        b.clicked.connect(lambda: self._ajout(self.to, OCOLS, {"code": "G_48", "date": dt.date.today().isoformat()}))
        hb.addWidget(b)
        b = QPushButton("Supprimer")
        b.setObjectName("secondaire")
        b.clicked.connect(lambda: self.to.removeRow(self.to.currentRow()))
        hb.addWidget(b)
        hb.addStretch(1)
        b = QPushButton("Enregistrer fournisseurs et offres")
        b.clicked.connect(self.enregistrer)
        hb.addWidget(b)
        v.addLayout(hb)
        lay.addWidget(g, 1)
        self.etat = QLabel()
        self.etat.setObjectName("sousTitre")
        lay.addWidget(self.etat)
        for x in self.d["fournisseurs"]:
            self._ajout(self.tf, FCOLS, x)
        for x in self.d["offres"]:
            self._ajout(self.to, OCOLS, x)

    def _table(self, cols):
        t = QTableWidget(0, len(cols))
        t.setHorizontalHeaderLabels([c[1] for c in cols])
        t.verticalHeader().setVisible(False)
        t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        return t

    def _ajout(self, t, cols, x):
        i = t.rowCount()
        t.insertRow(i)
        for j, (k, _) in enumerate(cols):
            v = x.get(k, "")
            if k == "transport_inclus":
                v = "oui" if v else "non"
            elif isinstance(v, float):
                v = f"{v:.6f}".rstrip("0").rstrip(".") if k in ("lat", "lon") else fr(v, 2).replace(" ", "")
            t.setItem(i, j, QTableWidgetItem(str(v)))

    def _lire(self, t, cols):
        out = []
        for i in range(t.rowCount()):
            x = {}
            for j, (k, _) in enumerate(cols):
                txt = t.item(i, j).text().strip() if t.item(i, j) else ""
                if k in ("lat", "lon", "prix"):
                    x[k] = _num(txt)
                elif k == "transport_inclus":
                    x[k] = txt.lower() in ("oui", "o", "1", "vrai", "x")
                else:
                    x[k] = txt
            out.append(x)
        return out

    def _localiser(self):
        i = self.tf.currentRow()
        if i < 0:
            QMessageBox.information(self, "PhytoQuant", "Sélectionnez d'abord un fournisseur.")
            return
        g = lambda j: self.tf.item(i, j).text() if self.tf.item(i, j) else ""
        d = DialogueAdresse(f"{g(2)} {g(3)}".strip() or g(0), "Localiser le fournisseur", self)
        if d.exec() and d.choix_resultat():
            label, lat, lon = d.choix_resultat()
            self.tf.setItem(i, 4, QTableWidgetItem(f"{lat:.6f}"))
            self.tf.setItem(i, 5, QTableWidgetItem(f"{lon:.6f}"))
            if not g(2):
                self.tf.setItem(i, 2, QTableWidgetItem(label))

    def enregistrer(self):
        self.d = {"fournisseurs": [f for f in self._lire(self.tf, FCOLS) if f["nom"]],
                  "offres": [o for o in self._lire(self.to, OCOLS) if o["code"] and o["fournisseur"]]}
        REG.enregistrer_fournisseurs(self.d)
        self.etat.setText(f"Enregistré · {len(self.d['fournisseurs'])} fournisseurs, {len(self.d['offres'])} offres.")
        self.modifie.emit()


class PageTarifs(QWidget):
    """Page « Prix » : articles, ouvrages composés, fournisseurs."""
    modifie = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.onglets = QTabWidget()
        self.articles = PagePrix()
        self.ouvrages = EditeurOuvrages()
        self.fournisseurs = EditeurFournisseurs()
        self.onglets.addTab(self.articles, "Articles et prix")
        self.onglets.addTab(self.ouvrages, "Ouvrages composés")
        self.onglets.addTab(self.fournisseurs, "Fournisseurs et offres")
        lay.addWidget(self.onglets)
        self.articles.modifie.connect(self._articles_modifies)
        self.ouvrages.modifie.connect(self.modifie)
        self.fournisseurs.modifie.connect(self.modifie)

    def _articles_modifies(self):
        self.ouvrages.rafraichir_articles()
        self.modifie.emit()


# ============================================================================ filières personnalisées
class PageFilieres(QWidget):
    modifie = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 16)
        t = QLabel("Filières")
        t.setObjectName("titre")
        lay.addWidget(t)
        aide = QLabel("Les filières livrées (en gris) ne se modifient pas ; créez vos propres filières à partir d'elles "
                      "(autre fabricant de filtres plantés, micro-station avec ses vraies dimensions…). Le catalogue des agréments "
                      "se charge depuis la liste officielle du ministère (fichier Excel).")
        aide.setWordWrap(True)
        aide.setObjectName("sousTitre")
        lay.addWidget(aide)
        self.onglets = QTabWidget()
        lay.addWidget(self.onglets, 1)
        # --- filières
        w = QWidget()
        h = QHBoxLayout(w)
        g = QVBoxLayout()
        self.liste = QListWidget()
        self.liste.currentRowChanged.connect(self._afficher)
        g.addWidget(self.liste)
        for lib, f in [("Nouvelle filière à partir de celle-ci", self._copier), ("Supprimer ma filière", self._supprimer)]:
            b = QPushButton(lib)
            b.setObjectName("secondaire")
            b.clicked.connect(f)
            g.addWidget(b)
        h.addLayout(g, 1)
        d = QVBoxLayout()
        self.info = QLabel()
        self.info.setWordWrap(True)
        d.addWidget(self.info)
        self.json = QPlainTextEdit()
        self.json.setStyleSheet("font-family: Menlo, Consolas, monospace; font-size: 12px;")
        d.addWidget(self.json, 1)
        hb = QHBoxLayout()
        b = QPushButton("Vérifier")
        b.setObjectName("secondaire")
        b.clicked.connect(lambda: self._verifier(True))
        hb.addWidget(b)
        self.b_enr = QPushButton("Enregistrer ma filière")
        self.b_enr.clicked.connect(self._enregistrer)
        hb.addWidget(self.b_enr)
        hb.addStretch(1)
        d.addLayout(hb)
        aide2 = QLabel("Champs utiles : nom, famille (phyto, microstation, fte_fs…), modeles (liste d'EH), fv / fh (surface "
                       "« par_eh » ou « table »), lits_fv, couches_fv (nom, granulo, ep, dens, ok, code article), revanche_fv, "
                       "dimensions (micro-station : {\"EH\": [longueur, largeur]}), agrement, source, description, entretien.")
        aide2.setWordWrap(True)
        aide2.setObjectName("sousTitre")
        d.addWidget(aide2)
        h.addLayout(d, 2)
        self.onglets.addTab(w, "Filières")
        # --- catalogue
        w = QWidget()
        v = QVBoxLayout(w)
        hb = QHBoxLayout()
        self.filtre = QLineEdit()
        self.filtre.setPlaceholderText("Rechercher un dispositif, un fabricant, un numéro d'agrément…")
        self.filtre.textChanged.connect(self._filtrer)
        hb.addWidget(self.filtre, 1)
        b = QPushButton("Importer la liste officielle (Excel)…")
        b.clicked.connect(self._importer_catalogue)
        hb.addWidget(b)
        b = QPushButton("Créer une filière depuis ce dispositif")
        b.setObjectName("secondaire")
        b.clicked.connect(self._depuis_catalogue)
        hb.addWidget(b)
        v.addLayout(hb)
        self.tc = QTableWidget(0, 5)
        self.tc.setHorizontalHeaderLabels(["Dénomination", "Fabricant / titulaire", "N° d'agrément", "Capacité (EH)", "Type"])
        self.tc.verticalHeader().setVisible(False)
        self.tc.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tc.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tc.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        v.addWidget(self.tc, 1)
        lien = QLabel("<a href='https://www.assainissement-non-collectif.developpement-durable.gouv.fr/'>Portail de l'assainissement "
                      "non collectif</a> : téléchargez la liste des dispositifs agréés, puis importez-la ici.")
        lien.setOpenExternalLinks(True)
        lien.setObjectName("sousTitre")
        v.addWidget(lien)
        self.onglets.addTab(w, "Catalogue des agréments")
        self.catalogue = REG.charger_catalogue_agrements()
        self._remplir_catalogue()
        self._remplir()

    # ---- filières
    def _remplir(self, selection=None):
        self.cles = list(FILIERES)
        self.liste.blockSignals(True)
        self.liste.clear()
        for k in self.cles:
            it = QListWidgetItem(("★ " if FILIERES[k].get("perso") else "") + FILIERES[k]["nom"])
            if not FILIERES[k].get("perso"):
                it.setForeground(Qt.gray)
            self.liste.addItem(it)
        self.liste.blockSignals(False)
        self.liste.setCurrentRow(self.cles.index(selection) if selection in self.cles else 0)

    def _afficher(self, i):
        if not (0 <= i < len(self.cles)):
            return
        k = self.cles[i]
        F = {x: y for x, y in FILIERES[k].items() if x != "perso"}
        perso = FILIERES[k].get("perso")
        self.info.setText(f"<b>{F['nom']}</b> — identifiant <code>{k}</code> — " + ("votre filière (modifiable)" if perso else "filière livrée (lecture seule)"))
        self.json.setPlainText(json.dumps(F, ensure_ascii=False, indent=2))
        self.json.setReadOnly(not perso)
        self.b_enr.setEnabled(bool(perso))

    def _cle(self):
        i = self.liste.currentRow()
        return self.cles[i] if 0 <= i < len(self.cles) else None

    def _verifier(self, afficher=False):
        try:
            F = json.loads(self.json.toPlainText())
        except ValueError as ex:
            QMessageBox.warning(self, "PhytoQuant", f"Texte mal formé : {ex}")
            return None
        for champ in ("nom", "famille"):
            if champ not in F:
                QMessageBox.warning(self, "PhytoQuant", f"Champ « {champ} » manquant.")
                return None
        cle = "__essai__"
        FILIERES[cle] = F
        try:
            eh = (F.get("modeles") or [5])[0] if F.get("famille") != "collectif" else 50
            r = calculer(Parametres(filiere=cle, eh=eh))
            if afficher:
                QMessageBox.information(self, "Vérification", f"Calcul réussi pour {r.modele} EH : {len(r.unites)} ouvrage(s), "
                                                             f"{sum(len(l) for _, l in r.sections)} lignes de quantitatif.")
            return F
        except Exception as ex:
            QMessageBox.warning(self, "Vérification", f"Le calcul échoue avec cette filière : {ex}")
            return None
        finally:
            FILIERES.pop(cle, None)

    def _copier(self):
        k = self._cle()
        if not k:
            return
        nom, ok = QInputDialog.getText(self, "Nouvelle filière", "Nom de la nouvelle filière :", text=FILIERES[k]["nom"] + " (ma version)")
        if not ok or not nom.strip():
            return
        F = {x: y for x, y in copy.deepcopy(FILIERES[k]).items() if x != "perso"}
        F["nom"] = nom.strip()
        perso = REG.charger_filieres_perso()
        cle = "perso_" + "".join(c if c.isalnum() else "_" for c in nom.lower())[:30]
        while cle in FILIERES:
            cle += "_2"
        perso[cle] = F
        REG.enregistrer_filieres_perso(perso)
        recharger_filieres()
        self._remplir(cle)
        self.modifie.emit()

    def _enregistrer(self):
        k = self._cle()
        if not k or not FILIERES[k].get("perso"):
            return
        F = self._verifier()
        if F is None:
            return
        perso = REG.charger_filieres_perso()
        perso[k] = F
        REG.enregistrer_filieres_perso(perso)
        recharger_filieres()
        self._remplir(k)
        self.modifie.emit()

    def _supprimer(self):
        k = self._cle()
        if not k or not FILIERES[k].get("perso"):
            QMessageBox.information(self, "PhytoQuant", "Seules vos filières peuvent être supprimées.")
            return
        if QMessageBox.question(self, "PhytoQuant", f"Supprimer « {FILIERES[k]['nom']} » ?") != QMessageBox.Yes:
            return
        perso = REG.charger_filieres_perso()
        perso.pop(k, None)
        REG.enregistrer_filieres_perso(perso)
        recharger_filieres()
        self._remplir()
        self.modifie.emit()

    # ---- catalogue
    def _remplir_catalogue(self):
        t = self.tc
        t.setRowCount(0)
        for d in self.catalogue:
            i = t.rowCount()
            t.insertRow(i)
            for j, k in enumerate(["denomination", "fabricant", "agrement", "capacite", "type"]):
                t.setItem(i, j, QTableWidgetItem(str(d.get(k, "") or "")))
        self.onglets.setTabText(1, f"Catalogue des agréments ({len(self.catalogue)})")

    def _filtrer(self, txt):
        txt = txt.lower()
        for i in range(self.tc.rowCount()):
            l = " ".join(self.tc.item(i, j).text() for j in range(5) if self.tc.item(i, j)).lower()
            self.tc.setRowHidden(i, bool(txt) and txt not in l)

    def _importer_catalogue(self):
        chemin, _ = QFileDialog.getOpenFileName(self, "Liste des dispositifs agréés", "", "Tableaux (*.xlsx *.csv)")
        if not chemin:
            return
        try:
            if chemin.lower().endswith(".csv"):
                from ..engine.suivi import lire_csv
                with open(chemin, encoding="utf-8-sig", errors="replace") as f:
                    lignes = lire_csv(f.read())
            else:
                from openpyxl import load_workbook
                wb = load_workbook(chemin, data_only=True, read_only=True)
                lignes = []
                for ws in wb.worksheets:
                    lignes += [list(r) for r in ws.iter_rows(values_only=True)]
            self.catalogue = lire_catalogue(lignes)
            REG.enregistrer_catalogue_agrements(self.catalogue)
            self._remplir_catalogue()
            QMessageBox.information(self, "Catalogue", f"{len(self.catalogue)} dispositifs importés.")
        except Exception as ex:
            QMessageBox.warning(self, "PhytoQuant", f"Import impossible : {ex}")

    def _depuis_catalogue(self):
        i = self.tc.currentRow()
        if not (0 <= i < len(self.catalogue)):
            QMessageBox.information(self, "PhytoQuant", "Sélectionnez un dispositif du catalogue.")
            return
        d = self.catalogue[i]
        base = "phyto" if "plant" in (d.get("type") or "").lower() or "phyto" in (d.get("denomination") or "").lower() else "microstation"
        F = copy.deepcopy(FILIERES_STANDARD["aq_fv" if base == "phyto" else "microstation"])
        F["nom"] = f"{d.get('denomination', 'Dispositif')} — {d.get('fabricant', '')}".strip(" —")
        F["agrement"] = d.get("agrement", "")
        F["source"] = f"Agrément {d.get('agrement', '')} — données dimensionnelles à reprendre du guide d'utilisation"
        eh = [int(x) for x in str(d.get("capacite", "")).replace("à", "-").replace(" ", "").split("-") if x.isdigit()]
        if eh and base == "microstation":
            F["modeles"] = list(range(min(eh), max(eh) + 1))
            F["dimensions"] = {str(m): [round(2.2 + 0.25 * m, 2), round(1.2 + 0.05 * m, 2)] for m in F["modeles"]}
        perso = REG.charger_filieres_perso()
        cle = "perso_" + "".join(c if c.isalnum() else "_" for c in F["nom"].lower())[:30]
        while cle in FILIERES:
            cle += "_2"
        perso[cle] = F
        REG.enregistrer_filieres_perso(perso)
        recharger_filieres()
        self.onglets.setCurrentIndex(0)
        self._remplir(cle)
        self.modifie.emit()
        QMessageBox.information(self, "Filière créée", "Filière créée avec des dimensions génériques : reprenez les surfaces, "
                                                      "couches et dimensions du guide d'utilisation du fabricant, puis enregistrez.")


def lire_catalogue(lignes) -> list:
    """Repère les colonnes de la liste officielle (dénomination, titulaire, n° d'agrément, capacité, type)."""
    cles = {"denomination": ["dénomination", "denomination", "nom commercial", "dispositif", "modèle", "modele", "gamme"],
            "fabricant": ["titulaire", "fabricant", "société", "societe", "constructeur"],
            "agrement": ["n° d'agrément", "numéro d'agrément", "agrément", "agrement", "n°"],
            "capacite": ["capacité", "capacite", "eh", "équivalents", "equivalents"],
            "type": ["type", "procédé", "procede", "filière", "filiere", "famille"]}
    out = []
    idx = None
    for row in lignes:
        cells = [str(c).strip() if c is not None else "" for c in row]
        if idx is None:
            low = [c.lower() for c in cells]
            trouve = {}
            for k, mots in cles.items():
                for j, c in enumerate(low):
                    if c and any(m in c for m in mots) and j not in trouve.values():
                        trouve[k] = j
                        break
            if "denomination" in trouve and ("agrement" in trouve or "fabricant" in trouve):
                idx = trouve
            continue
        if not any(cells):
            continue
        d = {k: cells[j] if j < len(cells) else "" for k, j in idx.items()}
        if d.get("denomination"):
            out.append(d)
    if idx is None:
        raise ValueError("colonnes non reconnues (il faut au moins « Dénomination » et « Titulaire » ou « Agrément »).")
    return out

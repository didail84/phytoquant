"""Réglages version 3 : IA Gemini, prix lissés et transport, seuils d'analyses, thème, mises à jour, Everwin, rappels, sauvegarde."""
from __future__ import annotations

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QGroupBox, QFormLayout, QLineEdit, QComboBox, QCheckBox, QDoubleSpinBox, QSpinBox, QPushButton,
                               QLabel, QPlainTextEdit, QHBoxLayout, QFileDialog, QMessageBox, QAbstractSpinBox)

from ..engine import reglages as REG, ia as IA, sauvegarde as SV
from ..engine.calcul import fr
from .prix_vue import PageReglages
from .dialogues import DialogueAdresse
from .tache import lancer


def _ds(mn, mx, pas, suf, dec=2, v=0.0):
    w = QDoubleSpinBox()
    w.setRange(mn, mx)
    w.setSingleStep(pas)
    w.setDecimals(dec)
    w.setSuffix(suf)
    w.setButtonSymbols(QAbstractSpinBox.NoButtons)
    w.setValue(v)
    return w


class PageReglagesV3(PageReglages):
    donnees_restaurees = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        r = self.r
        # --- position de l'entreprise (départ des tournées)
        g = QGroupBox("POSITION DE L'ENTREPRISE")
        f = QFormLayout(g)
        self.pos = QLabel(self._txt_pos())
        f.addRow("Départ des tournées", self.pos)
        b = QPushButton("Localiser l'entreprise…")
        b.setObjectName("secondaire")
        b.clicked.connect(self._localiser)
        f.addRow(b)
        self.col1.insertWidget(self.col1.count() - 1, g)

        # --- affichage, mises à jour, terrain, Everwin, rappel
        g = QGroupBox("AFFICHAGE, MISES À JOUR ET MODE TERRAIN")
        f = QFormLayout(g)
        self.theme = QComboBox()
        self.theme.addItem("Clair", "clair")
        self.theme.addItem("Sombre", "sombre")
        self.theme.setCurrentIndex(max(0, self.theme.findData(r.get("theme", "clair"))))
        f.addRow("Thème (au prochain lancement)", self.theme)
        self.maj = QCheckBox("Rechercher une nouvelle version au démarrage")
        self.maj.setChecked(bool(r.get("maj", {}).get("verifier", True)))
        f.addRow(self.maj)
        self.depot = QLineEdit(r.get("maj", {}).get("depot", "didail84/phytoquant"))
        f.addRow("Dépôt GitHub", self.depot)
        self.port = QSpinBox()
        self.port.setRange(1024, 65000)
        self.port.setValue(int(r.get("terrain", {}).get("port", 8765)))
        self.port.setButtonSymbols(QAbstractSpinBox.NoButtons)
        f.addRow("Port du mode terrain", self.port)
        self.sep = QComboBox()
        for s, lib in [(";", "point-virgule ;"), (",", "virgule ,"), ("\t", "tabulation")]:
            self.sep.addItem(lib, s)
        self.sep.setCurrentIndex(max(0, self.sep.findData(r.get("everwin", {}).get("separateur", ";"))))
        f.addRow("Séparateur du fichier Everwin", self.sep)
        self.col2.insertWidget(self.col2.count() - 1, g)

        g = QGroupBox("COURRIEL DE RAPPEL D'ENTRETIEN")
        f = QFormLayout(g)
        self.objet = QLineEdit(r.get("rappel", {}).get("objet", ""))
        f.addRow("Objet", self.objet)
        self.texte = QPlainTextEdit(r.get("rappel", {}).get("texte", ""))
        self.texte.setFixedHeight(130)
        f.addRow(self.texte)
        aide = QLabel("Mots remplacés : {client} {commune} {filiere} {date} {type} {entreprise}")
        aide.setObjectName("sousTitre")
        f.addRow(aide)
        self.col2.insertWidget(self.col2.count() - 1, g)

        # --- colonne 3
        g = QGroupBox("INTELLIGENCE ARTIFICIELLE (GEMINI)")
        f = QFormLayout(g)
        self.cle = QLineEdit(r.get("ia", {}).get("cle_gemini", ""))
        self.cle.setEchoMode(QLineEdit.Password)
        f.addRow("Clé Gemini", self.cle)
        self.modele = QComboBox()
        self.modele.setEditable(True)
        for m in ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-flash-latest"]:
            self.modele.addItem(m)
        self.modele.setCurrentText(r.get("ia", {}).get("modele", "gemini-3.8-flash"))
        f.addRow("Modèle", self.modele)
        lien = QLabel(f"<a href='{IA.LIEN_CLE}'>Obtenir une clé gratuite (Google AI Studio)</a>")
        lien.setOpenExternalLinks(True)
        f.addRow(lien)
        b = QPushButton("Tester la clé")
        b.setObjectName("secondaire")
        b.clicked.connect(self._tester)
        f.addRow(b)
        self.col3.addWidget(g)

        T = r.get("transport", {})
        P = r.get("prix", {})
        g = QGroupBox("PRIX LISSÉS ET TRANSPORT DES GRANULATS")
        f = QFormLayout(g)
        self.lisses = QCheckBox("Chiffrer avec les prix lissés")
        self.lisses.setChecked(bool(P.get("utiliser_lisses")))
        f.addRow(self.lisses)
        self.hausse = _ds(-20, 50, 0.5, " % / an", 1, float(P.get("hausse_annuelle", 3)))
        f.addRow("Hausse prévue", self.hausse)
        self.mois = QSpinBox()
        self.mois.setRange(1, 60)
        self.mois.setSuffix(" mois")
        self.mois.setValue(int(P.get("mois_lissage", 12)))
        self.mois.setButtonSymbols(QAbstractSpinBox.NoButtons)
        f.addRow("Moyenne sur", self.mois)
        self.cap = _ds(1, 40, 1, " t", 1, float(T.get("capacite_t", 19)))
        f.addRow("Charge d'un camion", self.cap)
        self.ckm = _ds(0, 20, 0.1, " € / km", 2, float(T.get("cout_km", 2.2)))
        f.addRow("Coût au kilomètre", self.ckm)
        self.forf = _ds(0, 1000, 5, " € / rotation", 2, float(T.get("forfait_rotation", 45)))
        f.addRow("Forfait chargement", self.forf)
        self.fact = _ds(1, 3, 0.05, "", 2, float(T.get("facteur_route", 1.3)))
        f.addRow("Facteur route / vol d'oiseau", self.fact)
        self.ddef = _ds(0, 500, 1, " km", 0, float(T.get("distance_defaut_km", 25)))
        f.addRow("Distance si non localisé", self.ddef)
        self.mcher = QCheckBox("Choisir le fournisseur le moins cher rendu chantier")
        self.mcher.setChecked(bool(T.get("choisir_moins_cher", True)))
        f.addRow(self.mcher)
        self.col3.addWidget(g)

        A = r.get("analyses", {})
        g = QGroupBox("SEUILS DES ANALYSES (mg/L)")
        f = QFormLayout(g)
        self.seuils = {}
        for k in ("DBO5", "DCO", "MES"):
            self.seuils[k] = _ds(0, 10000, 1, " mg/L", 0, float(A.get(k, 0)))
            f.addRow(k, self.seuils[k])
        self.col3.addWidget(g)

        g = QGroupBox("SAUVEGARDE DE MES DONNÉES")
        f = QFormLayout(g)
        aide = QLabel("Prix, ouvrages, fournisseurs, réglages, filières et parc dans un seul fichier. Une copie automatique "
                      "est faite chaque jour (10 dernières gardées).")
        aide.setWordWrap(True)
        aide.setObjectName("sousTitre")
        f.addRow(aide)
        h = QHBoxLayout()
        for lib, fn in [("Exporter…", self._exporter), ("Restaurer…", self._restaurer), ("Copies automatiques", self._dossier)]:
            b = QPushButton(lib)
            b.setObjectName("secondaire")
            b.clicked.connect(fn)
            h.addWidget(b)
        f.addRow(h)
        self.col3.addWidget(g)
        self.col3.addStretch(1)

    def _txt_pos(self):
        e = self.r.get("entreprise", {})
        return f"{e.get('lat', 0):.5f}, {e.get('lon', 0):.5f}" if e.get("lat") else "non localisée"

    def _localiser(self):
        e = self.r.get("entreprise", {})
        d = DialogueAdresse(" ".join(x for x in [e.get("adresse", ""), e.get("cp_ville", "")] if x) or e.get("nom", ""),
                            "Localiser l'entreprise", self)
        if d.exec() and d.choix_resultat():
            _, lat, lon = d.choix_resultat()
            self.r.setdefault("entreprise", {}).update(lat=lat, lon=lon)
            self.pos.setText(self._txt_pos())
            self.enregistrer()

    def _completer(self, r):
        r["entreprise"]["lat"] = self.r.get("entreprise", {}).get("lat", 0.0)
        r["entreprise"]["lon"] = self.r.get("entreprise", {}).get("lon", 0.0)
        r["theme"] = self.theme.currentData()
        r["maj"] = {"verifier": self.maj.isChecked(), "depot": self.depot.text().strip()}
        r["terrain"] = {"port": self.port.value()}
        r.setdefault("everwin", {})["separateur"] = self.sep.currentData()
        r["rappel"] = {"objet": self.objet.text(), "texte": self.texte.toPlainText()}
        r["ia"] = {"cle_gemini": self.cle.text().strip(), "modele": self.modele.currentText().strip()}
        r["prix"] = {"utiliser_lisses": self.lisses.isChecked(), "hausse_annuelle": self.hausse.value(), "mois_lissage": self.mois.value()}
        r["transport"] = {"capacite_t": self.cap.value(), "cout_km": self.ckm.value(), "forfait_rotation": self.forf.value(),
                          "facteur_route": self.fact.value(), "distance_defaut_km": self.ddef.value(),
                          "choisir_moins_cher": self.mcher.isChecked()}
        r["analyses"] = {k: w.value() for k, w in self.seuils.items()}

    def _tester(self):
        def fini(rep, err):
            if err:
                QMessageBox.warning(self, "Gemini", err)
            else:
                QMessageBox.information(self, "Gemini", f"La clé fonctionne. Réponse : {rep[:200]}")

        lancer(self, IA.question, self.cle.text().strip(), self.modele.currentText().strip(), "Réponds juste « OK ».", "Test.",
               rappel=fini)

    def _exporter(self):
        import datetime as dt
        chemin, _ = QFileDialog.getSaveFileName(self, "Sauvegarde complète", f"PhytoQuant_sauvegarde_{dt.date.today().isoformat()}.json",
                                                "Sauvegarde (*.json)")
        if chemin:
            SV.exporter(chemin)
            QMessageBox.information(self, "PhytoQuant", "Sauvegarde enregistrée. Elle s'ouvre aussi dans la page Claude.")

    def _restaurer(self):
        chemin, _ = QFileDialog.getOpenFileName(self, "Restaurer une sauvegarde", "", "Sauvegarde (*.json)")
        if not chemin:
            return
        if QMessageBox.question(self, "PhytoQuant", "Remplacer vos données actuelles par celles de la sauvegarde ?\n"
                                                    "(une copie de sécurité est faite avant)") != QMessageBox.Yes:
            return
        try:
            msg = SV.importer(chemin)
        except Exception as ex:
            QMessageBox.warning(self, "PhytoQuant", f"Restauration impossible : {ex}")
            return
        QMessageBox.information(self, "PhytoQuant", msg + "\nRedémarrez PhytoQuant pour tout recharger.")
        self.donnees_restaurees.emit()

    def _dossier(self):
        d = REG.dossier_utilisateur() / "sauvegardes"
        d.mkdir(exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(d)))

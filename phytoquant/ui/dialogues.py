"""Boîtes de dialogue communes : recherche d'adresse (Base Adresse Nationale) et fond IGN."""
from __future__ import annotations

from PySide6.QtWidgets import (QDialog, QFormLayout, QLineEdit, QPushButton, QComboBox, QSpinBox, QCheckBox, QHBoxLayout,
                               QDialogButtonBox, QLabel, QMessageBox)

from ..engine import geo_web as G
from .tache import lancer


class DialogueAdresse(QDialog):
    def __init__(self, adresse="", titre="Localiser une adresse", parent=None):
        super().__init__(parent)
        self.setWindowTitle(titre)
        self.setMinimumWidth(520)
        self.f = QFormLayout(self)
        h = QHBoxLayout()
        self.adresse = QLineEdit(adresse)
        self.adresse.returnPressed.connect(self.chercher)
        h.addWidget(self.adresse, 1)
        b = QPushButton("Chercher")
        b.clicked.connect(self.chercher)
        h.addWidget(b)
        self.f.addRow("Adresse", h)
        self.resultats = QComboBox()
        self.f.addRow("Résultat", self.resultats)
        self.etat = QLabel("Saisissez l'adresse puis cliquez sur Chercher (connexion Internet nécessaire).")
        self.etat.setWordWrap(True)
        self.etat.setObjectName("sousTitre")
        self.f.addRow(self.etat)
        self.bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.bb.accepted.connect(self._ok)
        self.bb.rejected.connect(self.reject)
        self.ajouter_options()
        self.f.addRow(self.bb)
        if adresse.strip():
            self.chercher()

    def ajouter_options(self):
        pass

    def chercher(self):
        self.etat.setText("Recherche…")

        def fini(res, err):
            self.resultats.clear()
            if err:
                self.etat.setText(err)
                return
            for label, lat, lon in res or []:
                self.resultats.addItem(label, (label, lat, lon))
            self.etat.setText(f"{len(res or [])} résultat(s)." if res else "Aucune adresse trouvée.")

        lancer(self, G.geocoder, self.adresse.text(), rappel=fini)

    def _ok(self):
        if self.resultats.currentData() is None:
            QMessageBox.information(self, "PhytoQuant", "Cherchez puis choisissez une adresse.")
            return
        self.accept()

    def choix_resultat(self):
        return self.resultats.currentData()


class DialogueIGN(DialogueAdresse):
    def __init__(self, adresse="", parent=None):
        super().__init__(adresse, "Fond de plan IGN et cadastre", parent)

    def ajouter_options(self):
        self.couche = QComboBox()
        self.couche.addItem("Photo aérienne", "ortho")
        self.couche.addItem("Plan IGN", "plan")
        self.f.addRow("Fond", self.couche)
        self.taille = QSpinBox()
        self.taille.setRange(40, 400)
        self.taille.setSingleStep(20)
        self.taille.setValue(120)
        self.taille.setSuffix(" m de large")
        self.f.addRow("Zone", self.taille)
        self.cadastre = QCheckBox("Superposer le cadastre")
        self.cadastre.setChecked(True)
        self.f.addRow(self.cadastre)
        self.limites = QCheckBox("Tracer la parcelle comme limite de propriété")
        self.limites.setChecked(True)
        self.f.addRow(self.limites)
        info = QLabel("Données IGN gratuites (Géoplateforme), sans clé. L'adresse est placée au centre de l'habitation du plan.")
        info.setWordWrap(True)
        info.setObjectName("sousTitre")
        self.f.addRow(info)

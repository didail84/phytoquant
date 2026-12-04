"""Panneau de saisie des paramètres du projet."""
from __future__ import annotations

from PySide6.QtCore import Signal, Qt
from PySide6.QtWidgets import (QScrollArea, QWidget, QVBoxLayout, QGroupBox, QFormLayout, QDoubleSpinBox,
                               QSpinBox, QComboBox, QCheckBox, QLineEdit, QLabel, QAbstractSpinBox)

from ..engine.calcul import Parametres, FILIERES, PERMEABILITES, EXUTOIRES

M = {"suf": " m"}
Z = {"min": -500, "max": 5000, "pas": 0.05, "suf": " m"}

# (clé du groupe, titre, familles où il s'affiche (None = toujours), champs)
GROUPES = [
    ("chantier", "CHANTIER", None, [
        ("client", "Client", "", "texte", {}),
        ("adresse", "Adresse", "", "texte", {}),
        ("commune", "Commune", "", "texte", {}),
        ("reference", "Référence devis", "", "texte", {}),
    ]),
    ("projet", "PROJET", None, [
        ("filiere", "Filière", "", "choix", {"items": [(k, ("★ " if v.get("perso") else "") + v["nom"]) for k, v in FILIERES.items()]}),
        ("eh", "Équivalents-habitants", "= pièces principales en ANC", "entier", {"min": 1, "max": 2000}),
        ("exutoire", "Exutoire des eaux traitées", "", "choix", {"items": list(EXUTOIRES.items())}),
        ("tva", "TVA du devis", "", "reel", {"max": 30, "pas": 0.5, "suf": " %", "dec": 1}),
        ("date_travaux", "Date prévue des travaux", "AAAA-MM-JJ, sert aux prix lissés", "texte", {}),
    ]),
    ("plan", "PLAN DE POSITIONNEMENT", None, [
        ("dist_plan", "Mesurer les liaisons sur le plan", "", "case", {}),
        ("d1", "Habitation → 1er ouvrage", "longueur de collecte", "reel", {"max": 500, "pas": 0.5, **M}),
        ("d2", "Entre ouvrages", "", "reel", {"max": 200, "pas": 0.5, **M}),
        ("d3", "Dernier ouvrage → exutoire", "épandage ou point de rejet", "reel", {"max": 500, "pas": 0.5, **M}),
        ("w_fv", "Largeur intérieure d'un lit FV", "0 = automatique", "reel", {"max": 50, "pas": 0.1, "auto": True, **M}),
        ("w_fh", "Largeur intérieure FH / 2e étage", "0 = automatique", "reel", {"max": 50, "pas": 0.1, "auto": True, **M}),
    ]),
    ("gabions", "GABIONS PLASTIQUE RECYCLÉ", ("phyto", "collectif"), [
        ("g_h", "Hauteur", "", "reel", {"min": 0.3, "max": 3, "pas": 0.05, **M}),
        ("g_t", "Largeur", "", "reel", {"min": 0.1, "max": 1, "pas": 0.05, **M}),
        ("g_l", "Longueur d'un module", "à confirmer fabricant", "reel", {"min": 0.2, "max": 5, "pas": 0.1, **M}),
        ("g_remplir", "Remplir les gabions de pierres", "", "case", {}),
        ("g_dens", "Densité remplissage", "pierres 60/100 ≈ 1,5", "reel", {"min": 0.5, "max": 3, "pas": 0.05, "suf": " t/m³"}),
        ("p_fv", "Profondeur de fouille FV / 1er étage", "sous le terrain naturel", "reel", {"max": 3, "pas": 0.05, **M}),
        ("p_fh", "Profondeur de fouille FH / 2e étage", "sous le terrain naturel", "reel", {"max": 3, "pas": 0.05, **M}),
        ("surl", "Surlargeur de fouille par côté", "", "reel", {"max": 2, "pas": 0.05, **M}),
        ("rabat", "Rabat membrane sur gabion", "", "reel", {"max": 1, "pas": 0.05, **M}),
        ("geo_n", "Couches de géotextile", "2 = sous et sur la membrane", "entier", {"min": 0, "max": 3}),
        ("dr_sp", "Entraxe des drains", "", "reel", {"min": 0.3, "max": 5, "pas": 0.1, **M}),
        ("pl_dens", "Densité de plantation", "ANC ; le collectif utilise 4/m²", "reel", {"min": 1, "max": 12, "pas": 1, "suf": " u/m²", "dec": 0}),
        ("pouz", "Bande de pouzzolane FH", "Phytostation, côté sortie", "reel", {"max": 5, "pas": 0.1, **M}),
    ]),
    ("dtu", "PRÉTRAITEMENT ET FILIÈRES DTU", ("fte_epandage", "fte_fs", "fte_tertre", "microstation"), [
        ("prof_fte", "Fil d'eau d'entrée de la cuve", "sous le terrain naturel", "reel", {"max": 3, "pas": 0.05, **M}),
        ("ventil_l", "Longueur de ventilation", "jusqu'au faîtage", "reel", {"max": 30, "pas": 0.5, **M}),
        ("perm_tertre", "Sol sous le tertre", "", "choix", {"items": [("permeable", "Perméable"), ("peu", "Peu perméable")]}),
    ]),
    ("collectif", "COLLECTIF (> 20 EH)", ("collectif",), [
        ("debit_eh", "Volume par EH", "", "reel", {"min": 50, "max": 400, "pas": 5, "suf": " L/j", "dec": 0}),
        ("dco_eh", "DCO par EH", "", "reel", {"min": 60, "max": 200, "pas": 5, "suf": " g/j", "dec": 0}),
    ]),
    ("reseaux", "RÉSEAUX ET COMMANDES", None, [
        ("tr_largeur", "Largeur des tranchées réseaux", "", "reel", {"min": 0.2, "max": 1.5, "pas": 0.05, **M}),
        ("tr_prof", "Profondeur des tranchées réseaux", "sans altimétrie", "reel", {"min": 0.3, "max": 3, "pas": 0.05, **M}),
        ("lit_pose", "Lit de pose sable", "", "reel", {"max": 0.5, "pas": 0.05, **M}),
        ("barre", "Longueur des barres PVC", "", "reel", {"min": 1, "max": 6, "pas": 1, "suf": " m", "dec": 0}),
        ("chute", "Majoration chutes", "", "reel", {"max": 50, "pas": 1, "suf": " %", "dec": 0}),
    ]),
    ("epandage", "ÉPANDAGE DTU 64.1", None, [
        ("perm", "Perméabilité du sol", "test Porchet", "choix", {"items": [(k, v[0]) for k, v in PERMEABILITES.items()]}),
        ("pp", "Pièces principales", "0 = nombre d'EH", "entier", {"min": 0, "max": 50, "auto": True}),
        ("l_ligne", "Longueur visée par ligne", "30 m maximum", "reel", {"min": 3, "max": 40, "pas": 1, "suf": " m", "dec": 1}),
        ("e_w", "Largeur de tranchée", "", "reel", {"min": 0.3, "max": 1, "pas": 0.05, **M}),
        ("e_d", "Profondeur de tranchée", "0,60 à 1,00 m", "reel", {"min": 0.3, "max": 1.5, "pas": 0.05, **M}),
        ("g_sous", "Graviers sous tuyau", "", "reel", {"max": 0.5, "pas": 0.05, **M}),
        ("g_sur", "Graviers sur tuyau", "", "reel", {"max": 0.5, "pas": 0.05, **M}),
        ("entr", "Entraxe des tranchées", "", "reel", {"min": 0.5, "max": 5, "pas": 0.1, **M}),
        ("foi", "Coefficient de foisonnement", "", "reel", {"min": 1, "max": 2, "pas": 0.05}),
    ]),
    ("alti", "ALTIMÉTRIE ET PROFIL EN LONG", None, [
        ("alti", "Vérifier l'écoulement avec les cotes", "", "case", {}),
        ("z_maison", "TN à la sortie de l'habitation", "cote NGF ou relative", "reel", Z),
        ("prof_sortie", "Profondeur du fil d'eau en sortie", "sous le TN", "reel", {"max": 3, "pas": 0.05, **M}),
        ("z_u1", "TN au 1er ouvrage", "", "reel", Z),
        ("z_u2", "TN au 2e ouvrage", "", "reel", Z),
        ("z_ex", "TN à l'épandage", "", "reel", Z),
        ("z_rejet", "Fil d'eau du point de rejet", "si rejet au milieu", "reel", Z),
        ("pente_collecte", "Pente de collecte", "2 à 4 %", "reel", {"max": 10, "pas": 0.5, "suf": " %", "dec": 1}),
        ("pente_liaison", "Pente entre ouvrages", "", "reel", {"max": 10, "pas": 0.5, "suf": " %", "dec": 1}),
        ("pente_rejet", "Pente vers l'exutoire", "", "reel", {"max": 10, "pas": 0.5, "suf": " %", "dec": 1}),
    ]),
]


class Formulaire(QScrollArea):
    modifie = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("panneau")
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setMinimumWidth(370)
        self.setMaximumWidth(430)
        inner = QWidget()
        inner.setObjectName("panneauInterieur")
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(14, 4, 14, 14)
        self.champs = {}
        self.groupes = {}
        self._bloque = False
        for cle, titre, familles, champs in GROUPES:
            g = QGroupBox(titre)
            self.groupes[cle] = (g, familles)
            f = QFormLayout(g)
            f.setLabelAlignment(Qt.AlignLeft)
            f.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
            f.setContentsMargins(0, 8, 0, 0)
            f.setVerticalSpacing(6)
            for attr, lib, aide, typ, o in champs:
                w = self._creer(typ, o)
                w.setObjectName(attr)
                if aide:
                    w.setToolTip(aide)
                self.champs[attr] = (typ, w)
                if typ == "case":
                    w.setText(lib)
                    f.addRow(w)
                elif typ == "choix" and attr in ("filiere", "exutoire", "perm"):
                    f.addRow(QLabel(lib))
                    f.addRow(w)
                else:
                    txt = lib if not aide else f"{lib}<br><span style='color:#5B6B64;font-size:11px'>{aide}</span>"
                    l = QLabel(txt)
                    l.setWordWrap(True)
                    f.addRow(l, w)
            lay.addWidget(g)
        lay.addStretch(1)
        self.setWidget(inner)
        self.champs["filiere"][1].currentIndexChanged.connect(self._adapter)
        self.champs["dist_plan"][1].toggled.connect(self._adapter)
        self.champs["alti"][1].toggled.connect(self._adapter)

    def _creer(self, typ, o):
        if typ == "texte":
            w = QLineEdit()
            w.textChanged.connect(self._change)
        elif typ == "choix":
            w = QComboBox()
            for k, lib in o["items"]:
                w.addItem(lib, k)
            w.currentIndexChanged.connect(self._change)
        elif typ == "case":
            w = QCheckBox()
            w.toggled.connect(self._change)
        elif typ == "entier":
            w = QSpinBox()
            w.setRange(o.get("min", 0), o.get("max", 100))
            if o.get("auto"):
                w.setSpecialValueText("auto")
            w.setFixedWidth(110)
            w.setButtonSymbols(QAbstractSpinBox.NoButtons)
            w.setAlignment(Qt.AlignRight)
            w.valueChanged.connect(self._change)
        else:
            w = QDoubleSpinBox()
            w.setDecimals(o.get("dec", 2))
            w.setRange(o.get("min", 0.0), o.get("max", 100.0))
            w.setSingleStep(o.get("pas", 0.1))
            if o.get("suf"):
                w.setSuffix(o["suf"])
            if o.get("auto"):
                w.setSpecialValueText("auto")
            w.setFixedWidth(110)
            w.setButtonSymbols(QAbstractSpinBox.NoButtons)
            w.setAlignment(Qt.AlignRight)
            w.valueChanged.connect(self._change)
        return w

    def _adapter(self, *_):
        cle = self.champs["filiere"][1].currentData()
        fam = FILIERES.get(cle, {}).get("famille", "phyto")
        for g, familles in self.groupes.values():
            g.setVisible(familles is None or fam in familles)
        sans_exutoire = fam in ("fte_epandage", "fte_tertre") or (fam == "fte_fs" and not FILIERES[cle].get("draine"))
        self.champs["exutoire"][1].setEnabled(not sans_exutoire)
        plan = self.champs["dist_plan"][1].isChecked()
        for a in ("d1", "d2", "d3"):
            self.champs[a][1].setEnabled(not plan)
        alti = self.champs["alti"][1].isChecked()
        for a in ("z_maison", "prof_sortie", "z_u1", "z_u2", "z_ex", "z_rejet", "pente_collecte", "pente_liaison", "pente_rejet"):
            self.champs[a][1].setEnabled(alti)

    def _change(self, *_):
        if not self._bloque:
            self.modifie.emit()

    def valeurs(self) -> dict:
        d = {}
        for attr, (typ, w) in self.champs.items():
            if typ == "texte":
                d[attr] = w.text()
            elif typ == "choix":
                d[attr] = w.currentData()
            elif typ == "case":
                d[attr] = w.isChecked()
            else:
                d[attr] = w.value()
        return d

    def parametres(self, plan: dict | None = None) -> Parametres:
        d = self.valeurs()
        d["plan"] = plan or {}
        return Parametres.from_dict(d)

    def appliquer(self, p: Parametres):
        self._bloque = True
        try:
            d = p.to_dict()
            for attr, (typ, w) in self.champs.items():
                v = d.get(attr)
                if typ == "texte":
                    w.setText(v or "")
                elif typ == "choix":
                    w.setCurrentIndex(max(0, w.findData(v)))
                elif typ == "case":
                    w.setChecked(bool(v))
                else:
                    w.setValue(v)
        finally:
            self._bloque = False
        self._adapter()
        self.modifie.emit()

    def regler(self, attr, valeur):
        typ, w = self.champs[attr]
        if typ == "choix":
            w.setCurrentIndex(max(0, w.findData(valeur)))
        elif typ == "case":
            w.setChecked(bool(valeur))
        elif typ == "texte":
            w.setText(str(valeur))
        else:
            w.setValue(valeur)

"""Onglets du projet ajoutés en version 3 : Étude de sol, Ouvrages complémentaires, Réalisé, Assistant IA."""
from __future__ import annotations

import datetime as dt

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QGroupBox, QComboBox, QDoubleSpinBox,
                               QTableWidget, QTableWidgetItem, QHeaderView, QPushButton, QLabel, QTextBrowser,
                               QAbstractItemView, QFileDialog, QMessageBox, QInputDialog, QPlainTextEdit, QSplitter,
                               QGridLayout, QFrame, QAbstractSpinBox)

from ..engine import porchet as PO, suivi as SU, ia as IA, marches as MA
from ..engine.calcul import fr, FILIERES, ORDRE_LOTS, PERMEABILITES
from .style import C
from .tache import lancer


def _num(txt, defaut=0.0):
    try:
        return float(str(txt).replace(" ", "").replace(",", ".")) if str(txt).strip() else defaut
    except ValueError:
        return defaut


def _it(v, droite=False, couleur=None, gras=False):
    it = QTableWidgetItem(v)
    if droite:
        it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
    if couleur:
        it.setForeground(QColor(couleur))
    if gras:
        f = it.font()
        f.setBold(True)
        it.setFont(f)
    return it


def _spin(mn, mx, pas, suf, dec=1):
    w = QDoubleSpinBox()
    w.setRange(mn, mx)
    w.setSingleStep(pas)
    w.setDecimals(dec)
    w.setSuffix(suf)
    w.setButtonSymbols(QAbstractSpinBox.NoButtons)
    w.setFixedWidth(110)
    return w


# ============================================================================ étude de sol
class VueSol(QWidget):
    modifie = Signal()
    appliquer_perm = Signal(str)
    comparer = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._bloque = False
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)
        gauche = QVBoxLayout()
        g = QGroupBox("TEST DE PERMÉABILITÉ (PORCHET)")
        f = QFormLayout(g)
        self.methode = QComboBox()
        self.methode.addItem("Niveau constant (volume d'eau ajouté)", "constant")
        self.methode.addItem("Niveau variable (baisse de l'eau)", "variable")
        self.forme = QComboBox()
        self.forme.addItem("Trou rond (tarière)", "rond")
        self.forme.addItem("Trou carré", "carre")
        self.dim = _spin(50, 1000, 10, " mm", 0)
        self.h = _spin(1, 100, 1, " cm", 1)
        f.addRow("Méthode", self.methode)
        f.addRow("Forme du trou", self.forme)
        f.addRow("Diamètre ou côté", self.dim)
        f.addRow("Hauteur d'eau maintenue", self.h)
        gauche.addWidget(g)
        g = QGroupBox("MESURES PAR TROU")
        v = QVBoxLayout(g)
        self.t = QTableWidget(0, 4)
        self.t.verticalHeader().setVisible(False)
        self.t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        v.addWidget(self.t)
        hb = QHBoxLayout()
        b = QPushButton("Ajouter un trou")
        b.clicked.connect(lambda: self._ligne({}))
        hb.addWidget(b)
        b = QPushButton("Supprimer")
        b.setObjectName("secondaire")
        b.clicked.connect(self._suppr)
        hb.addWidget(b)
        hb.addStretch(1)
        v.addLayout(hb)
        gauche.addWidget(g, 1)
        g = QGroupBox("OBSERVATIONS DU SONDAGE")
        f = QFormLayout(g)
        self.nappe = _spin(0, 500, 5, " cm", 0)
        self.hydro = _spin(0, 500, 5, " cm", 0)
        self.roche = _spin(0, 500, 5, " cm", 0)
        self.pente = _spin(0, 100, 1, " %", 0)
        for w, lib in [(self.nappe, "Nappe à (0 = non vue)"), (self.hydro, "Traces d'hydromorphie à"), (self.roche, "Roche à"),
                       (self.pente, "Pente du terrain")]:
            w.setSpecialValueText("—")
            f.addRow(lib, w)
        gauche.addWidget(g)
        lay.addLayout(gauche, 1)

        droite = QVBoxLayout()
        self.res = QTextBrowser()
        droite.addWidget(self.res, 1)
        hb = QHBoxLayout()
        self.b_app = QPushButton("Appliquer cette perméabilité au projet")
        self.b_app.clicked.connect(self._appliquer)
        hb.addWidget(self.b_app)
        b = QPushButton("Comparer les filières possibles")
        b.setObjectName("secondaire")
        b.clicked.connect(self.comparer)
        hb.addWidget(b)
        droite.addLayout(hb)
        lay.addLayout(droite, 1)
        for w in (self.methode, self.forme):
            w.currentIndexChanged.connect(self._change)
        for w in (self.dim, self.h, self.nappe, self.hydro, self.roche, self.pente):
            w.valueChanged.connect(self._change)
        self.t.itemChanged.connect(self._change)
        self.methode.currentIndexChanged.connect(self._entetes)
        self.resultat = None
        self.charger({})

    def _entetes(self):
        var = self.methode.currentData() == "variable"
        self.t.setHorizontalHeaderLabels(["Trou", "Hauteur d'eau au début (cm)" if var else "Volume ajouté (L)",
                                          "Hauteur d'eau à la fin (cm)" if var else "—", "Durée (min)"])
        self.h.setEnabled(not var)
        self.forme.setEnabled(not var)

    def _ligne(self, e):
        self._bloque = True
        i = self.t.rowCount()
        self.t.insertRow(i)
        var = self.methode.currentData() == "variable"
        vals = [e.get("nom") or f"Trou {i + 1}", e.get("h1_cm" if var else "volume_l", ""), e.get("h2_cm", "") if var else "",
                e.get("duree_min", 10)]
        for j, v in enumerate(vals):
            self.t.setItem(i, j, QTableWidgetItem(fr(v, 2).replace(" ", "") if isinstance(v, (int, float)) else str(v)))
        self._bloque = False
        self._change()

    def _suppr(self):
        i = self.t.currentRow()
        if i >= 0:
            self.t.removeRow(i)
            self._change()

    def donnees(self) -> dict:
        var = self.methode.currentData() == "variable"
        essais = []
        for i in range(self.t.rowCount()):
            g = lambda j: self.t.item(i, j).text() if self.t.item(i, j) else ""
            e = {"nom": g(0), "duree_min": _num(g(3), 0)}
            if var:
                e.update(h1_cm=_num(g(1)), h2_cm=_num(g(2)))
            else:
                e["volume_l"] = _num(g(1))
            essais.append(e)
        return {"methode": self.methode.currentData(), "forme": self.forme.currentData(), "dim_mm": self.dim.value(),
                "h_cm": self.h.value(), "essais": essais, "nappe_cm": self.nappe.value(), "hydromorphie_cm": self.hydro.value(),
                "rocher_cm": self.roche.value(), "pente_pct": self.pente.value()}

    def charger(self, d: dict):
        self._bloque = True
        self.methode.setCurrentIndex(max(0, self.methode.findData(d.get("methode", "constant"))))
        self.forme.setCurrentIndex(max(0, self.forme.findData(d.get("forme", "rond"))))
        self.dim.setValue(float(d.get("dim_mm", 150) or 150))
        self.h.setValue(float(d.get("h_cm", 15) or 15))
        for w, k in [(self.nappe, "nappe_cm"), (self.hydro, "hydromorphie_cm"), (self.roche, "rocher_cm"), (self.pente, "pente_pct")]:
            w.setValue(float(d.get(k, 0) or 0))
        self._entetes()
        self.t.setRowCount(0)
        self._bloque = False
        for e in d.get("essais") or [{"nom": "Trou 1"}, {"nom": "Trou 2"}, {"nom": "Trou 3"}]:
            self._ligne(e)
        self._afficher()

    def _change(self, *_):
        if self._bloque:
            return
        self._afficher()
        self.modifie.emit()

    def _afficher(self):
        r = PO.analyser(self.donnees())
        self.resultat = r
        h = [f"<h3 style='color:{C['accent']}'>Résultat</h3>"]
        if r.k_moyen is None:
            h.append("<p>" + "<br>".join(r.recommandations) + "</p>")
            self.b_app.setEnabled(False)
        else:
            h.append("<table cellpadding='4'>" + "".join(f"<tr><td>{n}</td><td align='right'><b>{fr(k, 1)} mm/h</b></td></tr>" for n, k in r.valeurs)
                     + f"<tr><td><b>Moyenne</b></td><td align='right'><b style='font-size:16px'>{fr(r.k_moyen, 1)} mm/h</b></td></tr></table>")
            h.append(f"<p><b>{r.classe}</b> — perméabilité retenue pour le DTU : {PERMEABILITES[r.perm][0]}</p>")
            if r.alertes:
                h.append("<p style='color:#9A5B00'>" + "<br>".join(r.alertes) + "</p>")
            h.append("<h3 style='color:%s'>Recommandations</h3><ul>" % C["accent"] + "".join(f"<li>{x}</li>" for x in r.recommandations) + "</ul>")
            h.append("<h3 style='color:%s'>Filières possibles</h3><ul>" % C["accent"] +
                     "".join(f"<li>{FILIERES[k]['nom']}</li>" for k in r.filieres_conseillees if k in FILIERES) + "</ul>")
            self.b_app.setEnabled(True)
        h.append("<p style='color:#5B6B64;font-size:11px'>Calcul : niveau constant K = volume ajouté ÷ (surface mouillée × durée) ; "
                 "niveau variable K = r ÷ (2 Δt) × ln((h1 + r/2) ÷ (h2 + r/2)). Faire au moins 3 trous à la profondeur "
                 "du futur fond de fouille, après saturation du sol (4 h environ). Ces résultats ne remplacent pas une étude de sol.</p>")
        self.res.setHtml("".join(h))

    def _appliquer(self):
        if self.resultat and self.resultat.perm:
            self.appliquer_perm.emit(self.resultat.perm)


# ============================================================================ ouvrages complémentaires
class VueOuvrages(QWidget):
    modifie = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.bib = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)
        aide = QLabel("Ajoutez au devis des ouvrages composés de votre bibliothèque (murs en gabions, clôture, engazonnement…). "
                      "Ils sont chiffrés avec vos prix et apparaissent en une ligne chacun dans le devis. La bibliothèque se modifie "
                      "dans « Prix › Ouvrages composés ».")
        aide.setWordWrap(True)
        aide.setObjectName("sousTitre")
        lay.addWidget(aide)
        hb = QHBoxLayout()
        self.choix = QComboBox()
        hb.addWidget(self.choix, 1)
        self.q = _spin(0, 100000, 1, "", 2)
        self.q.setValue(1)
        hb.addWidget(self.q)
        b = QPushButton("Ajouter")
        b.clicked.connect(self._ajouter)
        hb.addWidget(b)
        b = QPushButton("Retirer la ligne")
        b.setObjectName("secondaire")
        b.clicked.connect(self._retirer)
        hb.addWidget(b)
        lay.addLayout(hb)
        self.t = QTableWidget(0, 4)
        self.t.setHorizontalHeaderLabels(["Ouvrage", "Quantité", "Unité", "Prix de vente HT"])
        self.t.verticalHeader().setVisible(False)
        self.t.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.t.itemChanged.connect(self._edite)
        lay.addWidget(self.t, 1)
        self.lignes = []
        self._bloque = False

    def bibliotheque(self, bib):
        self.bib = bib
        self.choix.clear()
        for o in bib:
            self.choix.addItem(f"{o['designation']} ({o.get('unite', 'u')})", o["code"])

    def charger(self, lignes):
        self.lignes = [dict(x) for x in (lignes or [])]
        self._remplir()

    def _remplir(self, prix=None):
        self._bloque = True
        noms = {o["code"]: o for o in self.bib}
        self.t.setRowCount(0)
        for i, l in enumerate(self.lignes):
            o = noms.get(l["code"], {"designation": l["code"] + " (absent de la bibliothèque)", "unite": ""})
            self.t.insertRow(i)
            a = _it(o["designation"])
            a.setFlags(a.flags() & ~Qt.ItemIsEditable)
            self.t.setItem(i, 0, a)
            self.t.setItem(i, 1, _it(fr(float(l.get("quantite") or 0), 2), True))
            u = _it(o.get("unite", ""))
            u.setFlags(u.flags() & ~Qt.ItemIsEditable)
            self.t.setItem(i, 2, u)
            pv = (prix or {}).get(i)
            p = _it(fr(pv, 2) + " €" if pv is not None else "—", True)
            p.setFlags(p.flags() & ~Qt.ItemIsEditable)
            self.t.setItem(i, 3, p)
        self._bloque = False

    def afficher_prix(self, ch):
        prix = {}
        if ch:
            k = ch.coefficient
            for l in ch.lignes:
                if l.groupe:
                    prix[l.groupe[0]] = prix.get(l.groupe[0], 0.0) + l.debourse * k
        self._remplir(prix)

    def _ajouter(self):
        if self.choix.currentData() and self.q.value() > 0:
            self.lignes.append({"code": self.choix.currentData(), "quantite": self.q.value()})
            self._remplir()
            self.modifie.emit()

    def _retirer(self):
        i = self.t.currentRow()
        if 0 <= i < len(self.lignes):
            self.lignes.pop(i)
            self._remplir()
            self.modifie.emit()

    def _edite(self, it):
        if self._bloque or it.column() != 1:
            return
        self.lignes[it.row()]["quantite"] = _num(it.text(), 0)
        self.modifie.emit()


# ============================================================================ prévu / réalisé
class Tuile(QFrame):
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
        self.s = QLabel("")
        self.s.setObjectName("tuileS")
        for w in (k, self.v, self.s):
            l.addWidget(w)


class VueSuivi(QWidget):
    modifie = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.realise = {"heures": [], "achats": []}
        self.lots = list(ORDRE_LOTS)
        self._bloque = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)
        g = QGridLayout()
        self.tu = {}
        for i, k in enumerate(["Coût prévu", "Coût engagé", "Résultat prévu", "Résultat estimé", "Heures"]):
            self.tu[k] = Tuile(k)
            g.addWidget(self.tu[k], 0, i)
        lay.addLayout(g)
        self.expl = QLabel()
        self.expl.setWordWrap(True)
        self.expl.setStyleSheet(f"background:{C['surface']};border:1px solid {C['ligne']};border-radius:4px;padding:6px 10px;")
        lay.addWidget(self.expl)
        split = QSplitter(Qt.Vertical)
        self.t_lots = QTableWidget(0, 7)
        self.t_lots.setHorizontalHeaderLabels(["Lot", "Heures prévues", "Heures réelles", "Coût prévu", "Coût engagé", "Dépassement", "Consommé"])
        self.t_lots.verticalHeader().setVisible(False)
        self.t_lots.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.t_lots.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        split.addWidget(self.t_lots)
        bas = QWidget()
        hb = QHBoxLayout(bas)
        hb.setContentsMargins(0, 0, 0, 0)
        for cle, titre, cols in [("heures", "HEURES RÉELLES", ["Date", "Nom", "Lot", "Heures", "Taux €/h (vide = réglages)"]),
                                 ("achats", "ACHATS RÉELS", ["Date", "Fournisseur", "Désignation", "Lot", "Montant HT"])]:
            gb = QGroupBox(titre)
            v = QVBoxLayout(gb)
            t = QTableWidget(0, len(cols))
            t.setHorizontalHeaderLabels(cols)
            t.verticalHeader().setVisible(False)
            t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
            t.itemChanged.connect(lambda *_a, c=cle: self._edite(c))
            setattr(self, f"t_{cle}", t)
            v.addWidget(t)
            h2 = QHBoxLayout()
            b = QPushButton("Ajouter")
            b.clicked.connect(lambda _=False, c=cle: self._ajouter(c))
            h2.addWidget(b)
            b = QPushButton("Supprimer")
            b.setObjectName("secondaire")
            b.clicked.connect(lambda _=False, c=cle: self._supprimer(c))
            h2.addWidget(b)
            if cle == "heures":
                b = QPushButton("Importer le pointage…")
                b.setObjectName("secondaire")
                b.clicked.connect(self._importer)
                h2.addWidget(b)
            h2.addStretch(1)
            v.addLayout(h2)
            hb.addWidget(gb)
        split.addWidget(bas)
        lay.addWidget(split, 1)
        self.reference = ""

    def charger(self, realise, reference=""):
        self.realise = {"heures": list((realise or {}).get("heures", [])), "achats": list((realise or {}).get("achats", []))}
        self.reference = reference
        self._remplir()

    def _remplir(self):
        self._bloque = True
        for cle, champs in [("heures", ["date", "nom", "lot", "heures", "taux"]), ("achats", ["date", "fournisseur", "designation", "lot", "montant"])]:
            t = getattr(self, f"t_{cle}")
            t.setRowCount(0)
            for i, x in enumerate(self.realise[cle]):
                t.insertRow(i)
                for j, c in enumerate(champs):
                    v = x.get(c, "")
                    t.setItem(i, j, _it(fr(v, 2) if isinstance(v, (int, float)) and c in ("heures", "taux", "montant") else str(v or ""),
                                        c in ("heures", "taux", "montant")))
        self._bloque = False

    def _edite(self, cle):
        if self._bloque:
            return
        champs = ["date", "nom", "lot", "heures", "taux"] if cle == "heures" else ["date", "fournisseur", "designation", "lot", "montant"]
        t = getattr(self, f"t_{cle}")
        out = []
        for i in range(t.rowCount()):
            d = {}
            for j, c in enumerate(champs):
                txt = t.item(i, j).text() if t.item(i, j) else ""
                d[c] = _num(txt, 0) if c in ("heures", "montant") else (_num(txt, 0) if c == "taux" and txt.strip() else txt)
            out.append(d)
        self.realise[cle] = out
        self.modifie.emit()

    def _ajouter(self, cle):
        lot, ok = QInputDialog.getItem(self, "Lot", "Lot concerné :", self.lots + ["Locations", "Autre"], 0, True)
        if not ok:
            return
        d = {"date": dt.date.today().isoformat(), "lot": lot}
        d.update({"nom": "", "heures": 7.0, "taux": ""} if cle == "heures" else {"fournisseur": "", "designation": "", "montant": 0.0})
        self.realise[cle].append(d)
        self._remplir()
        self.modifie.emit()

    def _supprimer(self, cle):
        t = getattr(self, f"t_{cle}")
        i = t.currentRow()
        if 0 <= i < len(self.realise[cle]):
            self.realise[cle].pop(i)
            self._remplir()
            self.modifie.emit()

    def _importer(self):
        chemin, _ = QFileDialog.getOpenFileName(self, "Importer le pointage", "", "Tableaux (*.xlsx *.csv)")
        if not chemin:
            return
        try:
            if chemin.lower().endswith(".csv"):
                with open(chemin, encoding="utf-8-sig", errors="replace") as f:
                    lignes = SU.lire_csv(f.read())
            else:
                from openpyxl import load_workbook
                ws = load_workbook(chemin, data_only=True).active
                lignes = [list(r) for r in ws.iter_rows(values_only=True)]
            filtre, ok = QInputDialog.getText(self, "Chantier", "Ne garder que les lignes dont la colonne chantier contient "
                                              "(laisser vide pour tout prendre) :", text=self.reference)
            if not ok:
                return
            h, msg = SU.importer_pointage(lignes, filtre)
            self.realise["heures"] += h
            self._remplir()
            self.modifie.emit()
            QMessageBox.information(self, "Pointage", msg)
        except Exception as ex:
            QMessageBox.warning(self, "PhytoQuant", f"Import impossible : {ex}")

    def afficher(self, ch, taux):
        if ch is None:
            return
        s = SU.suivre(ch, self.realise, taux)
        e = lambda x: fr(x, 0) + " €"
        self.tu["Coût prévu"].v.setText(e(s.cout_prevu))
        self.tu["Coût engagé"].v.setText(e(s.cout_reel))
        self.tu["Coût engagé"].s.setText(f"{fr(s.cout_reel / s.cout_prevu * 100 if s.cout_prevu else 0, 0)} % du prévu")
        self.tu["Résultat prévu"].v.setText(e(s.resultat_prevu))
        self.tu["Résultat estimé"].v.setText(e(s.resultat_reel))
        self.tu["Résultat estimé"].s.setText("prévu moins les dépassements constatés")
        self.tu["Résultat estimé"].v.setStyleSheet(f"color:{'#A33B2B' if s.resultat_reel < s.resultat_prevu - 1 else '#2E7D4F'}")
        self.tu["Heures"].v.setText(f"{fr(s.heures_reelles, 0)} / {fr(s.heures_prevues, 0)} h")
        self.tu["Heures"].s.setText(f"{fr(s.avancement_heures * 100, 0)} % des heures prévues")
        self.expl.setText("<b>Où se joue la marge :</b> " + (" · ".join(s.explications) if s.explications
                                                              else ("aucun dépassement constaté pour l'instant." if s.cout_reel
                                                                    else "saisissez les heures et achats réels pour comparer au devis.")))
        t = self.t_lots
        t.setRowCount(0)
        for x in s.lots:
            i = t.rowCount()
            t.insertRow(i)
            vals = [x.lot, fr(x.heures_prevues, 1), fr(x.heures_reelles, 1), e(x.cout_prevu), e(x.cout_reel),
                    ("+" + e(x.depassement)) if x.depassement >= 1 else "—", f"{fr(x.consomme * 100, 0)} %"]
            for j, v in enumerate(vals):
                col = "#A33B2B" if (j == 5 and x.depassement >= 1) or (j == 6 and x.consomme > 1.0) else None
                t.setItem(i, j, _it(v, j > 0, col, j == 5 and x.depassement >= 1))


# ============================================================================ assistant IA
class VueAssistant(QWidget):
    def __init__(self, contexte, reglages, parent=None):
        super().__init__(parent)
        self.contexte, self.reglages = contexte, reglages
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)
        aide = QLabel("Posez une question sur ce projet (choix de filière, quantités, points de vigilance, texte pour le client…). "
                      "L'assistant Gemini répond à partir des données du projet ; ses réponses sont des estimations à vérifier.")
        aide.setWordWrap(True)
        aide.setObjectName("sousTitre")
        lay.addWidget(aide)
        self.q = QPlainTextEdit()
        self.q.setPlaceholderText("Ex. : Quels sont les points de vigilance pour ce chantier ? Rédige un paragraphe pour expliquer la filière au client.")
        self.q.setFixedHeight(80)
        lay.addWidget(self.q)
        hb = QHBoxLayout()
        self.b = QPushButton("Demander à l'IA")
        self.b.clicked.connect(self._demander)
        hb.addWidget(self.b)
        hb.addStretch(1)
        lay.addLayout(hb)
        self.rep = QTextBrowser()
        lay.addWidget(self.rep, 1)

    def _demander(self):
        q = self.q.toPlainText().strip()
        if not q:
            return
        R = self.reglages()
        ia = R.get("ia", {})
        self.b.setEnabled(False)
        self.rep.setHtml("<p><i>Réflexion en cours…</i></p>")

        def fini(rep, err):
            self.b.setEnabled(True)
            if err:
                self.rep.setHtml(f"<p style='color:#A33B2B'>{err}</p>")
            else:
                txt = (rep or "").replace("&", "&amp;").replace("<", "&lt;").replace("\n", "<br>")
                self.rep.setHtml(f"<p style='color:#9A5B00'><i>Réponse de l'IA (estimation à vérifier)</i></p><p>{txt}</p>")

        lancer(self, IA.question, ia.get("cle_gemini", ""), ia.get("modele", ""), q, self.contexte(), rappel=fini)

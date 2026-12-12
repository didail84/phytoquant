"""Fenêtre principale de PhytoQuant 3."""
from __future__ import annotations

import copy
import datetime as dt
import json
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QSettings, QTimer, QUrl, QRectF, QPointF, QSize
from PySide6.QtGui import (QAction, QKeySequence, QIcon, QPixmap, QPainter, QColor, QPen, QTextDocument, QPageSize,
                           QPainterPath, QGuiApplication, QImage, QDesktopServices)
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QLabel, QFrame, QTabWidget,
                               QTextBrowser, QFileDialog, QMessageBox, QToolBar, QGridLayout, QSizePolicy, QListWidget,
                               QListWidgetItem, QStackedWidget, QInputDialog, QScrollArea)
from PySide6.QtPrintSupport import QPrinter

from .. import __version__
from ..engine.calcul import Parametres, calculer, fr, HYPOTHESES, Resultat, FILIERES
from ..engine.chiffrage import chiffrer, comparer
from ..engine import export, reglages as REG, marches as MA, ia as IA, porchet as PO, maj as MAJ, sauvegarde as SV, suivi as SU, socle as SOCLE
from .formulaire import Formulaire
from .plan import EditeurPlan
from .profil import VueProfil
from .quantitatif import TableQuantitatif
from .chiffrage_vue import VueChiffrage, VuePlanning, VueComparatif
from .bibliotheques_vue import PageTarifs, PageFilieres
from .reglages_plus import PageReglagesV3
from .parc_plus import PageParcV3
from .projet_vues import VueSol, VueOuvrages, VueSuivi, VueAssistant
from .vue3d import Vue3D
from .dialogues import DialogueAdresse
from .tache import lancer as lancer_tache
from .style import QSS, NAV_QSS, C, ALERTE_COULEURS, THEME

EXT = "Projet PhytoQuant (*.phyto)"


def icone_app() -> QIcon:
    pm = QPixmap(256, 256)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor(C["accent"]))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(QRectF(8, 8, 240, 240), 48, 48)
    p.setBrush(QColor("#8DB8C9"))
    p.drawRect(QRectF(40, 170, 176, 34))
    p.setPen(QPen(QColor("#E7F2EC"), 12, Qt.SolidLine, Qt.RoundCap))
    for x, h, dx in ((80, 120, -18), (128, 140, 0), (176, 115, 20)):
        path = QPainterPath(QPointF(x, 180))
        path.quadTo(QPointF(x + dx * 0.3, 180 - h * 0.6), QPointF(x + dx, 180 - h))
        p.drawPath(path)
    p.end()
    return QIcon(pm)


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
        self.s.setWordWrap(True)
        for w in (k, self.v, self.s):
            l.addWidget(w)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def maj(self, v, s):
        self.v.setText(v)
        self.s.setText(s)


class FenetrePrincipale(QMainWindow):
    def __init__(self):
        super().__init__()
        self.settings = QSettings("PhytoQuant", "PhytoQuant")
        self.chemin: str | None = None
        self.modifie = False
        self.r: Resultat | None = None
        self.ch = None
        self.reglages = REG.charger_reglages()
        self.articles = REG.charger_prix()
        self.ouvrages = REG.charger_ouvrages()
        self.fournisseurs = REG.charger_fournisseurs()
        self._latlon = (0.0, 0.0)
        self.setWindowIcon(icone_app())
        self.resize(1480, 940)
        self._construire()
        self._menus()
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(150)
        self._timer.timeout.connect(self.recalculer)

        dernier = self.settings.value("derniers_parametres", "")
        try:
            p = Parametres.from_dict(json.loads(dernier)) if dernier else self._nouveaux_parametres()
        except Exception:
            p = self._nouveaux_parametres()
        self._charger_parametres(p)
        self.modifie = False
        self._titre()
        QTimer.singleShot(1500, self._au_demarrage)

    def _au_demarrage(self):
        try:
            SV.sauvegarde_auto()
        except Exception:
            pass
        M = self.reglages.get("maj", {})
        if M.get("verifier", True):
            lancer_tache(self, MAJ.verifier, M.get("depot", ""), rappel=self._maj_trouvee)

    def _maj_trouvee(self, res, err, silencieux=True):
        if not res:
            if not silencieux:
                QMessageBox.information(self, "Mises à jour", "PhytoQuant est à jour." if not err else
                                        "Impossible de vérifier les mises à jour (connexion ?).")
            return
        if QMessageBox.question(self, "Nouvelle version", f"PhytoQuant {res['version']} est disponible (vous avez la {__version__}).\n\n"
                                f"{res['notes'][:600]}\n\nOuvrir la page de téléchargement ?") == QMessageBox.Yes:
            QDesktopServices.openUrl(QUrl(res["url"]))

    def verifier_maj(self):
        lancer_tache(self, MAJ.verifier, self.reglages.get("maj", {}).get("depot", "didail84/phytoquant"),
                     rappel=lambda r, e: self._maj_trouvee(r, e, False))

    def _nouveaux_parametres(self) -> Parametres:
        return Parametres(tva=float(self.reglages.get("chiffrage", {}).get("tva", 10)))

    # ------------------------------------------------------------ interface
    def _construire(self):
        racine = QWidget()
        racine.setObjectName("racine")
        hl = QHBoxLayout(racine)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(0)
        self.nav = QListWidget()
        self.nav.setObjectName("nav")
        self.nav.setFixedWidth(150)
        self.nav.setStyleSheet(NAV_QSS)
        for t in ["Projet", "Parc des\ninstallations", "Prix et\nouvrages", "Filières", "Réglages"]:
            self.nav.addItem(QListWidgetItem(t))
        hl.addWidget(self.nav)
        self.pages = QStackedWidget()
        hl.addWidget(self.pages, 1)

        # ---- page projet
        page = QWidget()
        h = QHBoxLayout(page)
        h.setContentsMargins(14, 12, 14, 12)
        h.setSpacing(14)
        self.form = Formulaire()
        self.form.modifie.connect(self._sur_modif)
        h.addWidget(self.form)
        droite = QVBoxLayout()
        droite.setSpacing(8)
        entete = QHBoxLayout()
        t = QLabel(f"<span style='color:{C['encre']}'>Phyto</span><span style='color:{C['accent']}'>Quant</span>")
        t.setObjectName("titre")
        self.sous_titre = QLabel("")
        self.sous_titre.setObjectName("sousTitre")
        bt = QVBoxLayout()
        bt.setSpacing(0)
        bt.addWidget(t)
        bt.addWidget(self.sous_titre)
        entete.addLayout(bt, 1)
        v = QLabel(f"version {__version__}")
        v.setObjectName("sousTitre")
        entete.addWidget(v, 0, Qt.AlignRight | Qt.AlignTop)
        droite.addLayout(entete)
        g = QGridLayout()
        g.setSpacing(8)
        self.tuiles = {}
        for i, cle in enumerate(["Modèle", "Traitement", "Emprise", "Granulats", "Déblais", "Prix de vente HT", "Durée"]):
            tu = Tuile(cle)
            self.tuiles[cle] = tu
            g.addWidget(tu, 0, i)
        droite.addLayout(g)
        self.zone_alertes = QVBoxLayout()
        self.zone_alertes.setSpacing(3)
        self.zone_alertes.setContentsMargins(0, 0, 0, 0)
        za = QWidget()
        za.setObjectName("racine")
        za.setLayout(self.zone_alertes)
        self.scroll_alertes = QScrollArea()
        self.scroll_alertes.setWidget(za)
        self.scroll_alertes.setWidgetResizable(True)
        self.scroll_alertes.setFrameShape(QFrame.NoFrame)
        self.scroll_alertes.setMaximumHeight(96)
        droite.addWidget(self.scroll_alertes)
        self.onglets = QTabWidget()
        self.editeur = EditeurPlan()
        self.editeur.modifie.connect(self._sur_modif)
        self.editeur.statut.connect(lambda m: self.statusBar().showMessage(m))
        self.profil = VueProfil()
        self.table = TableQuantitatif()
        self.v_chiffrage = VueChiffrage()
        self.v_chiffrage.devis.connect(self.exporter_devis)
        self.v_chiffrage.bons.connect(self.exporter_bons)
        self.v_planning = VuePlanning()
        self.v_comp = VueComparatif()
        self.v_comp.calculer.connect(self.calculer_comparatif)
        self.v_comp.choisir.connect(lambda k: self.form.regler("filiere", k))
        self.hyp = QTextBrowser()
        self.hyp.setOpenExternalLinks(True)
        self.editeur.contexte = lambda: (self.r, self.reglages)
        self.v3d = Vue3D()
        self.v_sol = VueSol()
        self.v_sol.modifie.connect(self._sur_modif)
        self.v_sol.appliquer_perm.connect(self._appliquer_perm)
        self.v_sol.comparer.connect(lambda: self.onglets.setCurrentWidget(self.v_comp))
        self.v_ouv = VueOuvrages()
        self.v_ouv.bibliotheque(self.ouvrages)
        self.v_ouv.modifie.connect(self._sur_modif)
        self.v_suivi = VueSuivi()
        self.v_suivi.modifie.connect(self._sur_modif)
        self.v_ia = VueAssistant(self._contexte_ia, lambda: self.reglages)
        for w, lib in [(self.editeur, "Plan de positionnement"), (self.profil, "Profil en long"), (self.v3d, "Vue 3D"),
                       (self.v_sol, "Étude de sol"), (self.table, "Quantitatif"), (self.v_ouv, "Ouvrages"),
                       (self.v_chiffrage, "Chiffrage"), (self.v_planning, "Planning"), (self.v_suivi, "Réalisé"),
                       (self.v_comp, "Comparatif"), (self.v_ia, "Assistant IA"), (self.hyp, "Hypothèses et sources")]:
            self.onglets.addTab(w, lib)
        self.onglets.currentChanged.connect(self._onglet)
        droite.addWidget(self.onglets, 1)
        h.addLayout(droite, 1)
        self.pages.addWidget(page)

        # ---- autres pages
        self.p_parc = PageParcV3()
        self.p_parc.ouvrir_projet.connect(self._ouvrir_depuis_parc)
        self.pages.addWidget(self.p_parc)
        self.p_prix = PageTarifs()
        self.p_prix.modifie.connect(self._recharger_donnees)
        self.pages.addWidget(self.p_prix)
        self.p_fil = PageFilieres()
        self.p_fil.modifie.connect(self._filieres_modifiees)
        self.pages.addWidget(self.p_fil)
        self.p_reg = PageReglagesV3()
        self.p_reg.modifie.connect(self._recharger_donnees)
        self.pages.addWidget(self.p_reg)
        self.nav.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.nav.setCurrentRow(0)
        self.setCentralWidget(racine)
        self.statusBar().showMessage("Prêt")
        mention = QLabel(SOCLE.MENTION)
        mention.setObjectName("mention")
        mention.setStyleSheet("font-size:11px; font-weight:600; padding:0 8px;")
        self.statusBar().addPermanentWidget(mention)

    def _action(self, texte, slot, raccourci=None, barre=None):
        a = QAction(texte, self)
        if raccourci:
            a.setShortcut(raccourci)
        a.triggered.connect(slot)
        if barre is not None:
            barre.addAction(a)
        return a

    def _menus(self):
        tb = QToolBar("Outils")
        tb.setMovable(False)
        tb.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.addToolBar(tb)
        mf = self.menuBar().addMenu("Fichier")
        mf.addAction(self._action("Nouveau projet", self.nouveau, QKeySequence.New, tb))
        mf.addAction(self._action("Ouvrir…", self.ouvrir, QKeySequence.Open, tb))
        mf.addAction(self._action("Enregistrer", self.enregistrer, QKeySequence.Save, tb))
        mf.addAction(self._action("Enregistrer sous…", self.enregistrer_sous, QKeySequence.SaveAs))
        mf.addSeparator()
        tb.addSeparator()
        mf.addAction(self._action("Devis PDF…", self.exporter_devis, "Ctrl+D", tb))
        mf.addAction(self._action("Dossier SPANC PDF…", self.exporter_spanc, None, tb))
        mf.addAction(self._action("Bons de commande PDF…", self.exporter_bons, None, tb))
        mf.addAction(self._action("Rapport de chantier PDF…", self.exporter_pdf, "Ctrl+P", tb))
        mf.addAction(self._action("Exporter en Excel…", self.exporter_excel, "Ctrl+E", tb))
        mf.addAction(self._action("Envoyer le chiffrage vers Roseau Gestion", self.envoyer_lot))
        mf.addAction(self._action("Enregistrer le lot pour Roseau Gestion (fichier)…", self.exporter_lot))
        mf.addAction(self._action("Exporter le plan (image)…", self.exporter_png))
        mf.addAction(self._action("Exporter le plan (DXF)…", self.editeur.exporter_dxf))
        mf.addSeparator()
        mm = mf.addMenu("Marchés publics et Everwin")
        mm.addAction(self._action("BPU, DQE et DPGF (Excel)…", self.exporter_marches))
        mm.addAction(self._action("Mémoire technique (Word)…", self.exporter_memoire))
        mm.addAction(self._action("Export du devis vers Everwin…", self.exporter_everwin))
        mf.addAction(self._action("Exporter pour la page Claude…", self.exporter_page_claude))
        mf.addSeparator()
        tb.addSeparator()
        mf.addAction(self._action("Localiser le chantier (adresse)…", self.localiser_chantier))
        mf.addAction(self._action("Ajouter au parc des installations…", self.ajouter_au_parc, None, tb))
        mf.addSeparator()
        mf.addAction(self._action("Quitter", self.close, QKeySequence.Quit))
        me = self.menuBar().addMenu("Édition")
        me.addAction(self._action("Copier le quantitatif (pour Excel)", self.copier, "Ctrl+Shift+C"))
        me.addAction(self._action("Valeurs par défaut", self.defauts))
        ma = self.menuBar().addMenu("Affichage")
        ma.addAction(self._action("Ajuster le plan à la fenêtre", self.editeur.ajuster, "Ctrl+0"))
        from . import partage_qt
        partage_qt.ajouter_menu(self, "PhytoQuant", imprimer_raccourci=False)
        mh = self.menuBar().addMenu("Aide")
        mh.addAction(self._action("Ouvrir le dossier de mes données", self.ouvrir_dossier_donnees))
        mh.addAction(self._action("Rechercher une mise à jour", self.verifier_maj))
        mh.addAction(self._action("À propos de PhytoQuant", self.a_propos))

    # ------------------------------------------------------------ calcul
    def _sur_modif(self):
        self.modifie = True
        self._titre()
        self._timer.start()

    def _parametres(self) -> Parametres:
        p = self.form.parametres(self.editeur.plan)
        p.porchet = self.v_sol.donnees()
        p.ouvrages_ajoutes = list(self.v_ouv.lignes)
        p.realise = dict(self.v_suivi.realise)
        geo = (self.editeur.plan or {}).get("geo") or {}
        p.lat, p.lon = (geo.get("lat"), geo.get("lon")) if geo.get("lat") else self._latlon
        return p

    def _recharger_donnees(self):
        self.reglages = REG.charger_reglages()
        self.articles = REG.charger_prix()
        self.ouvrages = REG.charger_ouvrages()
        self.fournisseurs = REG.charger_fournisseurs()
        self.v_ouv.bibliotheque(self.ouvrages)
        self.v_ouv.charger(self.v_ouv.lignes)
        self.p_parc.maj_reglages()
        self.recalculer()

    def _filieres_modifiees(self):
        cle = self.form.champs["filiere"][1].currentData()
        combo = self.form.champs["filiere"][1]
        combo.blockSignals(True)
        combo.clear()
        for k, F in FILIERES.items():
            combo.addItem(("★ " if F.get("perso") else "") + F["nom"], k)
        combo.setCurrentIndex(max(0, combo.findData(cle)))
        combo.blockSignals(False)
        self.recalculer()

    def _appliquer_perm(self, perm):
        self.form.regler("perm", perm)
        self.statusBar().showMessage("Perméabilité de l'étude de sol appliquée au projet.")

    def _contexte_ia(self) -> str:
        if not self.r:
            return ""
        txt = MA.donnees_projet(self.r, self.ch, self.reglages)
        txt += "\nPoints d'attention : " + " | ".join(m for _, m in self.r.alertes)
        txt += "\nQuantitatif : " + " ; ".join(f"{l.designation} {fr(l.quantite, l.decimales)} {l.unite}" for _, l in self.r.toutes_lignes())[:6000]
        if self.ch:
            txt += f"\nPrix de vente HT {fr(self.ch.prix_vente_ht, 0)} €, déboursé sec {fr(self.ch.debourse_sec, 0)} €."
        return txt

    def recalculer(self):
        p = self._parametres()
        try:
            r = calculer(p, self.reglages)
            if self.editeur.dessiner(r):
                r = calculer(self._parametres(), self.reglages)
                self.editeur.dessiner(r)
            ch = chiffrer(r, self.articles, self.reglages, self.ouvrages, self.fournisseurs)
        except Exception as ex:  # une saisie ne doit jamais fermer le logiciel
            import traceback
            traceback.print_exc()
            self.statusBar().showMessage(f"Calcul impossible : {ex}")
            return
        self.r, self.ch = r, ch
        sauve = r.p.to_dict()
        sauve["plan"] = {k: v for k, v in sauve["plan"].items() if k != "fond"}
        self.settings.setValue("derniers_parametres", json.dumps(sauve))
        self.sous_titre.setText(f"{r.filiere['nom']} · {r.modele} EH" + (f" · {r.p.client}" if r.p.client else ""))
        self.tuiles["Modèle"].maj(f"{r.modele} EH", r.filiere.get("agrement", ""))
        self.tuiles["Traitement"].maj(f"{fr(r.surface_traitement, 1)} m²",
                                      " · ".join(f"{u.code} {fr(u.surface, 1)}" for u in r.unites if u.surface and not u.exutoire) or "cuve")
        self.tuiles["Emprise"].maj(f"{fr(r.emprise, 0)} m²", f"{len(r.unites)} ouvrage(s)" + (f" · {r.postes} relevage" if r.postes else ""))
        self.tuiles["Granulats"].maj(f"{fr(r.granulats_t, 1)} t", f"gabions {fr(r.gabions_ml, 1)} ml" if r.gabions_ml else "")
        self.tuiles["Déblais"].maj(f"{fr(r.deblais_m3, 1)} m³", "en place")
        self.tuiles["Prix de vente HT"].maj(f"{fr(ch.prix_vente_ht, 0)} €", f"TTC {fr(ch.ttc, 0)} €")
        self.tuiles["Durée"].maj(f"{fr(ch.jours, 1)} j", f"équipe de {ch.effectif}")
        while self.zone_alertes.count():
            w = self.zone_alertes.takeAt(0).widget()
            if w:
                w.deleteLater()
        ordre = {"erreur": 0, "attention": 1, "info": 2}
        for niv, msg in sorted(r.alertes, key=lambda a: ordre[a[0]]):
            t, f = ALERTE_COULEURS[niv]
            l = QLabel(msg)
            l.setWordWrap(True)
            l.setStyleSheet(f"background:{f};color:{t};border-radius:4px;padding:4px 10px;")
            self.zone_alertes.addWidget(l)
        self.scroll_alertes.setVisible(bool(r.alertes))
        self.profil.dessiner(r)
        self.v3d.dessiner(r, self.editeur.plan)
        self.table.remplir(r)
        self.v_chiffrage.remplir(ch)
        self.v_planning.remplir(ch)
        self.v_ouv.afficher_prix(ch)
        self.v_suivi.afficher(ch, float(self.reglages.get("chiffrage", {}).get("taux_horaire", 45)))
        self.hyp.setHtml(self._html_hypotheses(r))
        if self.onglets.currentWidget() is self.v_comp:
            self.calculer_comparatif()
        self.statusBar().showMessage(f"{r.filiere['nom']} · {r.modele} EH · {sum(len(l) for _, l in r.sections)} lignes · "
                                     f"{fr(ch.prix_vente_ht, 0)} € HT")

    def _onglet(self, i):
        if self.onglets.widget(i) is self.v_comp:
            self.calculer_comparatif()

    def calculer_comparatif(self):
        p = self._parametres()
        self.v_comp.remplir(comparer(p, self.articles, self.reglages, self.fournisseurs), p.filiere)

    def _html_hypotheses(self, r):
        li = "".join(f"<li style='margin-bottom:6px'>{h}</li>" for h in HYPOTHESES)
        src = [
            ("Filtres plantés agréés — portail ANC", "https://www.assainissement-non-collectif.developpement-durable.gouv.fr/les-filtres-plantes-agrees-a749.html"),
            ("Guide Jardi-Assainissement FV 2 à 20 EH", "https://www.assainissement-non-collectif.developpement-durable.gouv.fr/IMG/pdf/guide_utilisation_-_fv_geo_-_2a20eh_-fev18.pdf"),
            ("Guide Phytostation 3 à 18 EH", "https://www.assainissement-non-collectif.developpement-durable.gouv.fr/IMG/pdf/guide_d_utilisation_-_phytostation_annexes_-_3_a_18_eh_-_octobre_2018.pdf"),
            ("Fiche tranchées d'épandage (DTU 64.1)", "https://eau.seine-et-marne.fr/sites/eau.seine-et-marne.fr/files/media/downloads/anc-fiche-2-aout-2022-tranchee-depandage_0.pdf"),
            ("Fiche filtre à sable non drainé", "https://www.vienne-condrieu-agglomeration.fr/fileadmin/mediatheque/documents/Cycle_de_l_eau/Fiches_techniques/le_filtre_a_sable_vertical_non_draine.pdf"),
            ("Fiche filtre à sable drainé (SATESE 37)", "https://www.satese37.fr/wp-content/uploads/2023/06/anc-fiche-technique-8.pdf"),
            ("Fiche tertre d'infiltration (SATESE 37)", "https://satese37.fr/wp-content/uploads/2023/06/anc-fiche-technique-7.pdf"),
        ]
        ls = "".join(f"<li><a href='{u}'>{t}</a></li>" for t, u in src)
        F = r.filiere
        ent = "".join(f"<li>{x}</li>" for x in F.get("entretien", []))
        return (f"<div style='padding:10px;font-size:13px'><h3 style='color:{C['accent']}'>Filière sélectionnée</h3>"
                f"<p><b>{F['nom']}</b><br>{F.get('description', '')}<br><i>Source : {F.get('source', '')}</i></p>"
                f"<h3 style='color:{C['accent']}'>Entretien</h3><ul>{ent}</ul>"
                f"<h3 style='color:{C['accent']}'>Hypothèses de calcul</h3><ul>{li}</ul>"
                f"<h3 style='color:{C['accent']}'>Sources</h3><ul>{ls}</ul>"
                f"<h3 style='color:{C['accent']}'>Légende des origines</h3>"
                f"<p><b>Agrément</b> : fiche officielle · <b>DTU 64.1</b> : norme · <b>Calcul</b> : déduit du plan · "
                f"<b>À confirmer</b> : hypothèse à valider · <b>Info</b> : vérification non chiffrée</p></div>")

    # ------------------------------------------------------------ fichiers
    def _titre(self):
        nom = Path(self.chemin).name if self.chemin else "Sans titre"
        self.setWindowTitle(f"{'• ' if self.modifie else ''}{nom} — PhytoQuant")

    def _dossier(self):
        return self.settings.value("dossier", str(Path.home()))

    def _nom_defaut(self, ext):
        p = self._parametres()
        base = "_".join(x for x in [p.reference, p.client, p.commune] if x) or "PhytoQuant"
        base = "".join(ch if ch.isalnum() or ch in "-_ " else "_" for ch in base).strip()
        return str(Path(self._dossier()) / f"{base}{ext}")

    def _confirmer_abandon(self) -> bool:
        if not self.modifie or not self.chemin:
            return True
        rep = QMessageBox.question(self, "PhytoQuant", "Le projet a été modifié. L'enregistrer avant de continuer ?",
                                   QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
        if rep == QMessageBox.Save:
            return self.enregistrer()
        return rep == QMessageBox.Discard

    def _charger_parametres(self, p: Parametres):
        self.editeur.charger(p.plan)
        self.v_sol.charger(p.porchet or {})
        self.v_ouv.charger(p.ouvrages_ajoutes or [])
        self.v_suivi.charger(p.realise or {}, p.reference or p.client)
        self._latlon = (p.lat, p.lon)
        self.form.appliquer(p)
        self.recalculer()

    def nouveau(self):
        if not self._confirmer_abandon():
            return
        self.chemin = None
        self._charger_parametres(self._nouveaux_parametres())
        self.modifie = False
        self._titre()

    def defauts(self):
        p = self._parametres()
        d = Parametres(client=p.client, adresse=p.adresse, commune=p.commune, reference=p.reference, filiere=p.filiere,
                       eh=p.eh, plan=p.plan, tva=p.tva)
        self.form.appliquer(d)

    def ouvrir(self):
        if not self._confirmer_abandon():
            return
        chemin, _ = QFileDialog.getOpenFileName(self, "Ouvrir un projet", self._dossier(), EXT)
        if chemin:
            self.ouvrir_fichier(chemin)

    def ouvrir_fichier(self, chemin):
        try:
            with open(chemin, encoding="utf-8") as f:
                d = json.load(f)
            self._charger_parametres(Parametres.from_dict(d.get("parametres", d)))
            self.chemin = chemin
            self.settings.setValue("dossier", str(Path(chemin).parent))
            self.modifie = False
            self._titre()
            self.nav.setCurrentRow(0)
            self.statusBar().showMessage(f"Projet ouvert : {chemin}")
        except Exception as ex:
            QMessageBox.warning(self, "PhytoQuant", f"Impossible d'ouvrir ce fichier.\n{ex}")

    def _ouvrir_depuis_parc(self, params: dict):
        if not self._confirmer_abandon():
            return
        self.chemin = None
        self._charger_parametres(Parametres.from_dict(params))
        self.nav.setCurrentRow(0)
        self._titre()

    def enregistrer(self) -> bool:
        if not self.chemin:
            return self.enregistrer_sous()
        try:
            with open(self.chemin, "w", encoding="utf-8") as f:
                json.dump({"application": "PhytoQuant", "version": __version__,
                           "parametres": self._parametres().to_dict()}, f, ensure_ascii=False, indent=1)
        except OSError as ex:
            QMessageBox.warning(self, "PhytoQuant", f"Enregistrement impossible.\n{ex}")
            return False
        self.modifie = False
        self._titre()
        self.statusBar().showMessage(f"Enregistré : {self.chemin}")
        return True

    def enregistrer_sous(self) -> bool:
        chemin, _ = QFileDialog.getSaveFileName(self, "Enregistrer le projet", self._nom_defaut(".phyto"), EXT)
        if not chemin:
            return False
        if not chemin.lower().endswith(".phyto"):
            chemin += ".phyto"
        self.chemin = chemin
        self.settings.setValue("dossier", str(Path(chemin).parent))
        return self.enregistrer()

    # ------------------------------------------------------------ exports
    def _demander(self, titre, ext, filtre, suffixe=""):
        chemin, _ = QFileDialog.getSaveFileName(self, titre, self._nom_defaut(suffixe + ext), filtre)
        if chemin and not chemin.lower().endswith(ext):
            chemin += ext
        return chemin

    def _logo(self):
        chemin = self.reglages.get("entreprise", {}).get("logo")
        if chemin and Path(chemin).exists():
            img = QImage(chemin)
            if not img.isNull():
                return img
        return None

    def _pdf(self, html, chemin, ressources: dict):
        doc = QTextDocument()
        for nom, img in ressources.items():
            if img is not None:
                doc.addResource(QTextDocument.ImageResource, QUrl(nom), img)
        doc.setHtml(html)
        pr = QPrinter(QPrinter.HighResolution)
        pr.setOutputFormat(QPrinter.PdfFormat)
        pr.setPageSize(QPageSize(QPageSize.A4))
        pr.setOutputFileName(chemin)
        doc.print_(pr)

    def _ressources(self):
        logo = self._logo()
        return {"plan.png": self.editeur.image(1600), "profil.png": self.profil.image(1600), "logo.png": logo,
                "vue3d.png": self.v3d.scene.image(1600, 1000)}, ("logo.png" if logo is not None else None)

    def _html_sol(self) -> str:
        res = PO.analyser(self.v_sol.donnees())
        if res.k_moyen is None:
            return ""
        lignes = "".join(f"<tr><td>{n}</td><td class='q'>{fr(k, 1)} mm/h</td></tr>" for n, k in res.valeurs)
        return ("<h2>Étude de sol — perméabilité (Porchet)</h2><table><tr><th>Trou</th><th>K</th></tr>" + lignes +
                f"<tr class='tot'><td>Moyenne</td><td class='q'>{fr(res.k_moyen, 1)} mm/h</td></tr></table>"
                f"<p><b>{res.classe}</b>. " + " ".join(res.recommandations) + "</p>")

    def _apres_export(self, chemin, quoi):
        self.statusBar().showMessage(f"{quoi} : {chemin}")
        if QMessageBox.question(self, "PhytoQuant", f"{quoi} enregistré.\nL'ouvrir maintenant ?") == QMessageBox.Yes:
            QDesktopServices.openUrl(QUrl.fromLocalFile(chemin))

    def exporter_rapport_vers(self, chemin):
        res, _ = self._ressources()
        html = export.html_rapport(self.r, "plan.png", self.ch, "profil.png")
        html = html.replace("<h2>Quantitatif</h2>", self._html_sol() + "<h2>Vue d'ensemble</h2><p><img src='vue3d.png' width='600'></p>"
                            "<h2>Quantitatif</h2>", 1)
        self._pdf(html, chemin, res)

    def exporter_pdf(self):
        chemin = self._demander("Rapport de chantier", ".pdf", "PDF (*.pdf)", "_rapport")
        if chemin:
            try:
                self.exporter_rapport_vers(chemin)
                self._apres_export(chemin, "Rapport PDF")
            except Exception as ex:
                QMessageBox.warning(self, "PhytoQuant", f"Export impossible.\n{ex}")

    def _numero_devis(self):
        an = dt.date.today().year
        n = int(self.settings.value(f"devis_{an}", 0)) + 1
        return f"D{an}-{n:03d}", f"devis_{an}", n

    def exporter_devis_vers(self, chemin, numero):
        res, logo = self._ressources()
        self._pdf(export.html_devis(self.r, self.ch, self.reglages, numero, logo), chemin, res)

    def exporter_devis(self):
        numero, cle, n = self._numero_devis()
        numero, ok = QInputDialog.getText(self, "Devis", "Numéro du devis :", text=numero)
        if not ok:
            return
        chemin = self._demander("Devis", ".pdf", "PDF (*.pdf)", f"_devis_{numero}")
        if chemin:
            try:
                self.exporter_devis_vers(chemin, numero)
                self.settings.setValue(cle, n)
                self._apres_export(chemin, "Devis")
            except Exception as ex:
                QMessageBox.warning(self, "PhytoQuant", f"Export impossible.\n{ex}")

    def exporter_spanc_vers(self, chemin):
        res, logo = self._ressources()
        html = export.html_dossier_spanc(self.r, self.reglages, "plan.png", "profil.png", logo)
        html = html.replace("<h2>5. Distances", self._html_sol() + "<h2>Vue d'ensemble</h2><p><img src='vue3d.png' width='600'></p>"
                            "<h2>5. Distances", 1)
        self._pdf(html, chemin, res)

    def exporter_spanc(self):
        chemin = self._demander("Dossier SPANC", ".pdf", "PDF (*.pdf)", "_dossier_SPANC")
        if chemin:
            try:
                self.exporter_spanc_vers(chemin)
                self._apres_export(chemin, "Dossier SPANC")
            except Exception as ex:
                QMessageBox.warning(self, "PhytoQuant", f"Export impossible.\n{ex}")

    def exporter_bons_vers(self, chemin):
        res, logo = self._ressources()
        self._pdf(export.html_bons_commande(self.r, self.ch, self.reglages, logo), chemin, res)

    def exporter_bons(self):
        chemin = self._demander("Bons de commande", ".pdf", "PDF (*.pdf)", "_bons_de_commande")
        if chemin:
            try:
                self.exporter_bons_vers(chemin)
                self._apres_export(chemin, "Bons de commande")
            except Exception as ex:
                QMessageBox.warning(self, "PhytoQuant", f"Export impossible.\n{ex}")

    def exporter_excel(self):
        chemin = self._demander("Exporter en Excel", ".xlsx", "Classeur Excel (*.xlsx)")
        if chemin:
            try:
                export.vers_excel(self.r, chemin, self.ch)
                self._apres_export(chemin, "Classeur Excel")
            except Exception as ex:
                QMessageBox.warning(self, "PhytoQuant", f"Export Excel impossible.\n{ex}")

    def envoyer_lot(self):
        """Socle 3.0 : le chiffrage part directement dans la boîte de Roseau Gestion, qui ouvre « Importer des métrés »."""
        if not getattr(self, "ch", None):
            QMessageBox.information(self, "PhytoQuant", "Faites d'abord le chiffrage (onglet Chiffrage).")
            return
        try:
            p = self._parametres()
            doc = SOCLE.lot_depuis_chiffrage(self.ch, self.r)
            doc["chantier"] = " ".join(x for x in [p.reference, p.client, p.commune] if x) or doc.get("titre", "")
            doc["titre"] = doc["chantier"] or "Phyto-épuration"
            SOCLE.deposer("Roseau Gestion", doc)
            try:
                SOCLE.partager_projet(p)
            except Exception:  # noqa: BLE001
                pass
            ouvert = SOCLE.ouvrir_logiciel("Roseau Gestion")
            n = sum(len(l["lignes"]) for l in doc["lots"])
            QMessageBox.information(self, "PhytoQuant", f"{n} ligne(s) envoyée(s) à Roseau Gestion.\n\n"
                                    + ("Roseau Gestion s'ouvre et propose de créer le devis." if ouvert else
                                       "Ouvrez Roseau Gestion : il propose de créer le devis dès son ouverture (ou dans les 20 secondes s'il est déjà ouvert)."))
        except Exception as ex:
            QMessageBox.warning(self, "PhytoQuant", f"Envoi impossible.\n{ex}")

    def exporter_lot(self):
        """Lot d'échange « didail-lot » : Roseau Gestion › Devis › Importer des métrés."""
        if not getattr(self, "ch", None):
            QMessageBox.information(self, "PhytoQuant", "Faites d'abord le chiffrage (onglet Chiffrage).")
            return
        chemin = self._demander("Envoyer vers Roseau Gestion", ".json", "Lot pour Roseau Gestion (*.json)", "_lot")
        if not chemin:
            return
        try:
            doc = SOCLE.export_lot(self.ch, self.r, chemin)
            try:
                SOCLE.partager_projet(self._parametres())
            except Exception:  # noqa: BLE001 — la base commune est un plus, jamais un blocage
                pass
            n = sum(len(l["lignes"]) for l in doc["lots"])
            self.statusBar().showMessage(f"Lot pour Roseau Gestion : {chemin}")
            QMessageBox.information(self, "PhytoQuant", f"{n} ligne(s) enregistrée(s) dans :\n{chemin}\n\nDans Roseau Gestion : ouvrez le devis, puis « Importer des métrés » et choisissez ce fichier. "
                                    "Les quantités, les prix d'achat et les heures sont repris.")
        except Exception as ex:
            QMessageBox.warning(self, "PhytoQuant", f"Export impossible.\n{ex}")

    def exporter_png(self):
        chemin = self._demander("Exporter le plan", ".png", "Image PNG (*.png)", "_plan")
        if chemin:
            if self.editeur.image(2400).save(chemin):
                self.statusBar().showMessage(f"Plan exporté : {chemin}")
            else:
                QMessageBox.warning(self, "PhytoQuant", "Export de l'image impossible.")

    def copier(self):
        QGuiApplication.clipboard().setText(export.texte_tabule(self.r))
        self.statusBar().showMessage("Quantitatif copié : collez-le dans Excel (Ctrl+V / Cmd+V)")

    # ------------------------------------------------------------ v3 : marchés, Everwin, page Claude, localisation
    def exporter_marches(self):
        chemin = self._demander("BPU, DQE et DPGF", ".xlsx", "Classeur Excel (*.xlsx)", "_BPU_DQE_DPGF")
        if chemin:
            try:
                MA.exporter_marches(self.r, self.ch, self.reglages, chemin)
                self._apres_export(chemin, "BPU, DQE et DPGF")
            except Exception as ex:
                QMessageBox.warning(self, "PhytoQuant", f"Export impossible.\n{ex}")

    def exporter_memoire(self):
        chemin = self._demander("Mémoire technique", ".docx", "Document Word (*.docx)", "_memoire_technique")
        if not chemin:
            return
        textes = MA.textes_memoire_regles(self.r, self.ch, self.reglages)
        ia = self.reglages.get("ia", {})
        if ia.get("cle_gemini") and QMessageBox.question(
                self, "Mémoire technique", "Faire rédiger le mémoire par l'IA Gemini à partir des données du projet ?\n"
                                           "(Non : texte type prêt à compléter, sans IA)") == QMessageBox.Yes:
            donnees = MA.donnees_projet(self.r, self.ch, self.reglages)

            def travail():
                out = {}
                for cle, titre in MA.SECTIONS_MEMOIRE:
                    out[cle] = IA.rediger(ia["cle_gemini"], ia.get("modele", ""),
                                          f"Rédige la partie « {titre} » d'un mémoire technique de réponse à un marché public "
                                          f"de travaux d'assainissement, en 120 à 220 mots. Base-toi sur ce texte type : {textes[cle]}",
                                          donnees)
                return out

            def fini(res, err):
                if err:
                    QMessageBox.warning(self, "Mémoire technique", f"{err}\nLe texte type sans IA est utilisé.")
                    MA.exporter_memoire(self.r, self.ch, self.reglages, textes, chemin, False)
                else:
                    MA.exporter_memoire(self.r, self.ch, self.reglages, res, chemin, True)
                self._apres_export(chemin, "Mémoire technique")

            self.statusBar().showMessage("Rédaction du mémoire par l'IA en cours…")
            lancer_tache(self, travail, rappel=fini)
            return
        try:
            MA.exporter_memoire(self.r, self.ch, self.reglages, textes, chemin, False)
            self._apres_export(chemin, "Mémoire technique")
        except Exception as ex:
            QMessageBox.warning(self, "PhytoQuant", f"Export impossible.\n{ex}")

    def exporter_everwin(self):
        chemin, filtre = QFileDialog.getSaveFileName(self, "Export Everwin", self._nom_defaut("_Everwin.csv"),
                                                     "Fichier CSV (*.csv);;Classeur Excel (*.xlsx)")
        if not chemin:
            return
        if not chemin.lower().endswith((".csv", ".xlsx")):
            chemin += ".xlsx" if "xlsx" in filtre else ".csv"
        try:
            n = MA.exporter_everwin(self.r, self.ch, self.articles, self.reglages, chemin)
            QMessageBox.information(self, "Everwin", f"{n} lignes exportées. Les références viennent de la colonne « Réf. Everwin » "
                                                     "des prix (sinon le code PhytoQuant). Faites valider le format d'import par "
                                                     "votre administrateur Everwin.")
        except Exception as ex:
            QMessageBox.warning(self, "PhytoQuant", f"Export impossible.\n{ex}")

    def localiser_chantier(self):
        p = self._parametres()
        d = DialogueAdresse(" ".join(x for x in [p.adresse, p.commune] if x), "Localiser le chantier", self)
        if d.exec() and d.choix_resultat():
            label, lat, lon = d.choix_resultat()
            geo = self.editeur.plan.setdefault("geo", {})
            geo.update(lat=lat, lon=lon, adresse=label)
            self._latlon = (lat, lon)
            self._sur_modif()
            self.statusBar().showMessage(f"Chantier localisé : {label} (sert au transport des granulats).")

    def exporter_page_claude(self):
        import base64
        from PySide6.QtCore import QBuffer, QByteArray, QIODevice
        chemin = self._demander("Export pour la page Claude", ".json", "Fichier JSON (*.json)", "_consultation")
        if not chemin:
            return

        def b64(img, larg):
            if img is None:
                return ""
            img = img.scaledToWidth(larg, Qt.SmoothTransformation) if img.width() > larg else img
            ba = QByteArray()
            buf = QBuffer(ba)
            buf.open(QIODevice.WriteOnly)
            img.save(buf, "JPG", 82)
            return base64.b64encode(bytes(ba)).decode("ascii")

        r, ch = self.r, self.ch
        pr = r.p.to_dict()
        pr["plan"] = {k: v for k, v in pr["plan"].items() if k != "fond"}
        sol = PO.analyser(self.v_sol.donnees())
        su = SU.suivre(ch, self.v_suivi.realise, float(self.reglages.get("chiffrage", {}).get("taux_horaire", 45)))
        d = {
            "application": "PhytoQuant", "type": "projet_consultation", "version": __version__,
            "date": dt.datetime.now().isoformat(timespec="minutes"), "entreprise": self.reglages.get("entreprise", {}).get("nom", ""),
            "parametres": pr, "filiere": r.filiere["nom"], "modele": r.modele, "alertes": [list(a) for a in r.alertes],
            "resume": {"surface_traitement": r.surface_traitement, "emprise": r.emprise, "granulats_t": r.granulats_t,
                       "deblais_m3": r.deblais_m3, "postes": r.postes, "prix_vente_ht": ch.prix_vente_ht, "ttc": ch.ttc,
                       "debourse_sec": ch.debourse_sec, "jours": ch.jours, "heures": ch.heures, "coefficient": ch.coefficient},
            "unites": [{"nom": u.nom, "w": u.w, "L": u.L, "surface": u.surface} for u in r.unites],
            "quantitatif": [{"lot": lot, "designation": l.designation, "specification": l.specification, "quantite": l.quantite,
                             "unite": l.unite, "origine": l.origine, "decimales": l.decimales} for lot, l in r.toutes_lignes()],
            "devis": [{"lot": lot, "lignes": [{"designation": a, "specification": b, "quantite": c, "unite": u, "pu": pu, "total": t}
                                             for a, b, c, u, pu, t in ls]} for lot, ls in ch.lignes_devis()],
            "planning": [{"lot": ph.lot, "jours": ph.jours, "debut": ph.debut, "fin": ph.fin} for ph in ch.planning],
            "segments": [{"de": s.de, "vers": s.vers, "longueur": s.longueur, "pente": s.pente, "relevage": s.refoulement,
                          "hmt": s.hmt} for s in r.segments],
            "controles": [{"texte": c.texte, "objet": c.objet, "mesure": c.mesure, "minimum": c.minimum, "ok": c.ok} for c in r.controles],
            "sol": {"k_moyen": sol.k_moyen, "classe": sol.classe, "recommandations": sol.recommandations},
            "suivi": {"cout_prevu": su.cout_prevu, "cout_reel": su.cout_reel, "resultat_prevu": su.resultat_prevu,
                      "resultat_reel": su.resultat_reel, "explications": su.explications},
            "images": {"plan": b64(self.editeur.image(1400), 1400), "vue3d": b64(self.v3d.scene.image(1400, 875), 1400),
                       "profil": b64(self.profil.image(1400), 1400) if r.p.alti else ""},
        }
        with open(chemin, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        QMessageBox.information(self, "Page Claude", "Fichier prêt : ouvrez la page Claude PhytoQuant et importez-le pour consulter "
                                                     "ce projet sans rien installer.")

    def ajouter_au_parc(self):
        p = self._parametres()
        if not p.client:
            QMessageBox.information(self, "PhytoQuant", "Renseignez le client dans le panneau Chantier avant d'ajouter au parc.")
            return
        date, ok = QInputDialog.getText(self, "Ajouter au parc", "Date de mise en service (AAAA-MM-JJ) :",
                                        text=dt.date.today().isoformat())
        if not ok:
            return
        d = p.to_dict()
        d["plan"] = {k: v for k, v in d["plan"].items() if k != "fond"}
        self.p_parc.ajouter_projet(d, date)
        self.nav.setCurrentRow(1)

    def ouvrir_dossier_donnees(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(REG.dossier_utilisateur())))

    def a_propos(self):
        QMessageBox.about(self, "À propos de PhytoQuant",
                          f"<b>PhytoQuant</b> version {__version__}<br><br>Quantitatif, chiffrage et dossiers pour les "
                          "filières d'assainissement : filtres plantés agréés Aquatiris et InphytO, filières DTU 64.1, "
                          "micro-stations et collectif (filtres plantés 2 étages).<br><br>Vos données (prix, réglages, parc) "
                          f"sont dans : {REG.dossier_utilisateur()}<br><br>Les quantités et prix sont indicatifs : vérifiez-les "
                          "avec les guides de pose des fabricants, l'étude de sol et le SPANC."
                          f"<br><br><b>{SOCLE.MENTION}</b>")

    def closeEvent(self, e):
        if self._confirmer_abandon():
            self.p_parc.fermer()
            e.accept()
        else:
            e.ignore()


def lancer(argv=None):
    argv = argv if argv is not None else sys.argv
    app = QApplication(argv)
    app.setApplicationName("PhytoQuant")
    app.setOrganizationName("PhytoQuant")
    app.setStyle("Fusion")
    from .style import appliquer_palette
    appliquer_palette(app)
    app.setStyleSheet(QSS)
    app.setWindowIcon(icone_app())
    def _prevenir(e):
        if QMessageBox.question(None, "PhytoQuant", "Une erreur imprévue s'est produite ; elle a été notée.\n\n" + e["message"][:300]
                                + "\n\nLa signaler sur GitHub (page pré-remplie) ?") == QMessageBox.Yes:
            QDesktopServices.openUrl(QUrl(SOCLE.lien_github(e)))
    SOCLE.installer_plantages(REG.dossier_utilisateur(), __version__, _prevenir)
    try:  # socle 3.0 : inscription dans le Carrefour (les autres logiciels peuvent ouvrir PhytoQuant)
        SOCLE.inscrire(__version__)
    except Exception:  # noqa: BLE001
        pass
    w = FenetrePrincipale()
    if len(argv) > 1 and argv[1].lower().endswith(".phyto"):
        w.ouvrir_fichier(argv[1])
    w.show()
    return app.exec()

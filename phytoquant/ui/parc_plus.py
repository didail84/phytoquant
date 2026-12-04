"""Parc des installations, version 3 : rappels par courriel, tournée sur carte, analyses, mode terrain (rapports depuis un téléphone)."""
from __future__ import annotations

import base64
import csv
import datetime as dt
import html
import json
import math
import urllib.parse
from pathlib import Path

from PySide6.QtCore import Qt, Signal, QObject, QUrl, QRectF, QPointF, QDate
from PySide6.QtGui import QDesktopServices, QGuiApplication, QImage, QPainter, QColor, QPen, QPixmap, QFont, QTextDocument, QPageSize, QBrush
from PySide6.QtPrintSupport import QPrinter
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QMessageBox, QTableWidget, QTableWidgetItem,
                               QHeaderView, QAbstractItemView, QComboBox, QFormLayout, QDialog, QDialogButtonBox, QDateEdit,
                               QDoubleSpinBox, QLineEdit, QSpinBox, QFileDialog, QSplitter, QGroupBox, QListWidget, QListWidgetItem,
                               QAbstractSpinBox)

from ..engine import reglages as REG, geo_web as G
from ..engine.calcul import FILIERES, fr
from ..engine.parc import optimiser_tournee, texte_rappel
from ..engine.terrain import ServeurTerrain
from .parc_vue import PageParc, _t, _fr_date
from .tache import lancer
from .style import C

E = html.escape


class _Pont(QObject):
    rapport = Signal(int, dict, str)


class PageParcV3(PageParc):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.reglages = REG.charger_reglages()
        self.serveur = None
        self._pont = _Pont()
        self._pont.rapport.connect(self._rapport_recu)
        # --- boutons de rappel dans l'onglet Échéances
        lay_ech = self.onglets.widget(0).layout()
        hb = QHBoxLayout()
        for lib, f in [("Préparer le courriel de rappel", self._courriel), ("Copier le texte du rappel", self._copier_rappel)]:
            b = QPushButton(lib)
            b.setObjectName("secondaire")
            b.clicked.connect(f)
            hb.addWidget(b)
        hb.addStretch(1)
        lay_ech.addLayout(hb)
        # --- bouton Localiser dans la fiche
        barre = self.onglets.widget(1).layout().itemAt(0).layout()
        b = QPushButton("Localiser l'adresse…")
        b.setObjectName("secondaire")
        b.clicked.connect(self._localiser)
        barre.insertWidget(2, b)
        self._tab_tournee()
        self._tab_analyses()
        self._tab_terrain()

    def maj_reglages(self):
        self.reglages = REG.charger_reglages()

    # ================================================================ rappels
    def _echeance_choisie(self):
        i = self.t_ech.currentRow()
        if not (0 <= i < len(getattr(self, "_ech", []))):
            QMessageBox.information(self, "PhytoQuant", "Sélectionnez une échéance dans la liste.")
            return None, None
        e = self._ech[i]
        return e, self.parc.installation(e.installation_id)

    def _texte(self, e, ins):
        R = self.reglages.get("rappel", {})
        ent = self.reglages.get("entreprise", {}).get("nom", "")
        return R.get("objet", "Entretien"), texte_rappel(R.get("texte", ""), e, ins, ent)

    def _courriel(self):
        e, ins = self._echeance_choisie()
        if not e:
            return
        objet, corps = self._texte(e, ins)
        if not ins["email"]:
            QMessageBox.information(self, "PhytoQuant", "Pas d'adresse e-mail dans la fiche du client : le texte a été copié, "
                                                        "collez-le dans votre messagerie ou un SMS.")
            QGuiApplication.clipboard().setText(corps)
            return
        url = f"mailto:{ins['email']}?subject={urllib.parse.quote(objet)}&body={urllib.parse.quote(corps)}"
        if not QDesktopServices.openUrl(QUrl(url)):
            QGuiApplication.clipboard().setText(corps)
            QMessageBox.information(self, "PhytoQuant", "Aucune messagerie ne s'est ouverte : le texte est copié.")

    def _copier_rappel(self):
        e, ins = self._echeance_choisie()
        if e:
            QGuiApplication.clipboard().setText(self._texte(e, ins)[1])
            QMessageBox.information(self, "PhytoQuant", "Texte du rappel copié.")

    # ================================================================ localisation
    def _localiser(self):
        if not self.iid:
            QMessageBox.information(self, "PhytoQuant", "Sélectionnez une installation.")
            return
        from .dialogues import DialogueAdresse
        ins = self.parc.installation(self.iid)
        d = DialogueAdresse(f"{ins['adresse'] or ''} {ins['commune'] or ''}".strip(), "Localiser l'installation", self)
        if d.exec() and d.choix_resultat():
            _, lat, lon = d.choix_resultat()
            self.parc.localiser(self.iid, lat, lon)
            QMessageBox.information(self, "PhytoQuant", "Installation localisée.")

    # ================================================================ tournée
    def _tab_tournee(self):
        w = QWidget()
        v = QVBoxLayout(w)
        hb = QHBoxLayout()
        hb.addWidget(QLabel("Échéances des"))
        self.t_jours = QSpinBox()
        self.t_jours.setRange(1, 365)
        self.t_jours.setValue(30)
        self.t_jours.setSuffix(" prochains jours (retards compris)")
        hb.addWidget(self.t_jours)
        for lib, f, sec in [("Charger", self._charger_tournee, False), ("Localiser les adresses manquantes", self._localiser_tout, True),
                            ("Calculer la tournée", self._calculer_tournee, False), ("Ouvrir l'itinéraire", self._itineraire, True),
                            ("Feuille de tournée PDF…", self._pdf_tournee, True)]:
            b = QPushButton(lib)
            if sec:
                b.setObjectName("secondaire")
            b.clicked.connect(f)
            hb.addWidget(b)
        hb.addStretch(1)
        v.addLayout(hb)
        split = QSplitter()
        self.t_tour = _t(["Ordre", "Client", "Commune", "Échéance", "Date", "Localisée"], (1,))
        self.t_tour.setSelectionMode(QAbstractItemView.ExtendedSelection)
        split.addWidget(self.t_tour)
        self.carte = QLabel("La carte de la tournée s'affiche ici.")
        self.carte.setAlignment(Qt.AlignCenter)
        self.carte.setMinimumWidth(420)
        self.carte.setStyleSheet(f"background:{C['surface']};border:1px solid {C['ligne']};border-radius:4px")
        split.addWidget(self.carte)
        v.addWidget(split, 1)
        self.t_info = QLabel()
        self.t_info.setObjectName("sousTitre")
        v.addWidget(self.t_info)
        self.onglets.addTab(w, "Tournée")
        self._tournee = []

    def _charger_tournee(self):
        auj = dt.date.today()
        lim = auj + dt.timedelta(days=self.t_jours.value())
        vus, lst = set(), []
        for e in self.parc.echeances(self.t_jours.value()):
            if e.date <= lim and e.installation_id not in vus:
                vus.add(e.installation_id)
                ins = self.parc.installation(e.installation_id)
                lst.append({"id": ins["id"], "client": ins["client"], "commune": ins["commune"], "type": e.type,
                            "date": e.date, "lat": ins["lat"], "lon": ins["lon"], "adresse": ins["adresse"]})
        self._tournee = lst
        self._afficher_tournee()
        self.t_info.setText(f"{len(lst)} installation(s) à visiter. Localisez les adresses puis calculez la tournée.")

    def _afficher_tournee(self, ordre=False):
        t = self.t_tour
        t.setRowCount(0)
        for i, x in enumerate(self._tournee):
            t.insertRow(i)
            vals = [str(i + 1) if ordre else "", x["client"] or "", x["commune"] or "", x["type"], x["date"].strftime("%d/%m/%Y"),
                    "oui" if x["lat"] else "non"]
            for j, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if j == 5 and not x["lat"]:
                    it.setForeground(QColor("#A33B2B"))
                t.setItem(i, j, it)

    def _localiser_tout(self):
        manquants = [x for x in self._tournee if not x["lat"]]
        if not manquants:
            QMessageBox.information(self, "PhytoQuant", "Toutes les installations sont déjà localisées.")
            return

        def travail():
            ok = []
            for x in manquants:
                try:
                    res = G.geocoder(f"{x['adresse'] or ''} {x['commune'] or ''}".strip(), 1)
                    if res:
                        ok.append((x["id"], res[0][1], res[0][2]))
                except G.ErreurReseau:
                    pass
            return ok

        def fini(res, err):
            if err:
                QMessageBox.warning(self, "PhytoQuant", err)
                return
            for iid, lat, lon in res:
                self.parc.localiser(iid, lat, lon)
                for x in self._tournee:
                    if x["id"] == iid:
                        x["lat"], x["lon"] = lat, lon
            self._afficher_tournee()
            self.t_info.setText(f"{len(res)} adresse(s) localisée(s) sur {len(manquants)} (vérifiez celles qui restent dans les fiches).")

        lancer(self, travail, rappel=fini)

    def _depart(self):
        e = self.reglages.get("entreprise", {})
        if e.get("lat"):
            return float(e["lat"]), float(e["lon"])
        return None

    def _calculer_tournee(self):
        dep = self._depart()
        if not dep:
            QMessageBox.information(self, "PhytoQuant", "Localisez d'abord l'entreprise (Réglages › En-tête › Localiser l'entreprise).")
            return
        pts = [(x["id"], x["lat"], x["lon"]) for x in self._tournee if x["lat"]]
        if not pts:
            QMessageBox.information(self, "PhytoQuant", "Aucune installation localisée.")
            return
        ordre, km = optimiser_tournee(dep, pts)
        par_id = {x["id"]: x for x in self._tournee}
        sans = [x for x in self._tournee if not x["lat"]]
        self._tournee = [par_id[o[0]] for o in ordre] + sans
        self._afficher_tournee(True)
        f = float(self.reglages.get("transport", {}).get("facteur_route", 1.3))
        km_route = km * f
        heures = km_route / 50 + len(ordre) * 1.0
        self.t_info.setText(f"Tournée de {len(ordre)} arrêt(s) : environ {fr(km_route, 0)} km aller-retour par la route "
                            f"(estimation), soit {fr(heures, 1)} h avec 1 h par intervention.")
        self._carte(dep)

    def _carte(self, dep):
        pts = [dep] + [(x["lat"], x["lon"]) for x in self._tournee if x["lat"]]
        la = [p[0] for p in pts]
        lo = [p[1] for p in pts]
        m = 0.01 + 0.1 * max(max(la) - min(la), max(lo) - min(lo))
        bb = (min(la) - m, min(lo) - m, max(la) + m, max(lo) + m)

        def fini(res, err):
            larg = 900
            if res:
                data, w, h = res
                img = QImage.fromData(data).convertToFormat(QImage.Format_ARGB32)
            else:
                k = (bb[2] - bb[0]) / max(1e-6, (bb[3] - bb[1]) * math.cos(math.radians(bb[0])))
                img = QImage(larg, max(200, int(larg * k)), QImage.Format_ARGB32)
                img.fill(QColor(235, 240, 236))
            W, H = img.width(), img.height()

            def xy(lat, lon):
                x = (lon - bb[1]) / (bb[3] - bb[1]) * W
                ym = lambda a: math.log(math.tan(math.pi / 4 + math.radians(a) / 2))
                y = (ym(bb[2]) - ym(lat)) / (ym(bb[2]) - ym(bb[0])) * H
                return QPointF(x, y)

            pt = QPainter(img)
            pt.setRenderHint(QPainter.Antialiasing)
            pt.setPen(QPen(QColor(C["accent"]), 4))
            chemin = [xy(*dep)] + [xy(x["lat"], x["lon"]) for x in self._tournee if x["lat"]] + [xy(*dep)]
            for a, b in zip(chemin, chemin[1:]):
                pt.drawLine(a, b)
            f = QFont()
            f.setPixelSize(16)
            f.setBold(True)
            pt.setFont(f)
            for i, q in enumerate(chemin[1:-1], 1):
                pt.setPen(QPen(QColor("white"), 2))
                pt.setBrush(QColor("#A33B2B"))
                pt.drawEllipse(q, 13, 13)
                pt.drawText(QRectF(q.x() - 13, q.y() - 13, 26, 26), Qt.AlignCenter, str(i))
            pt.setBrush(QColor(C["accent"]))
            pt.drawRect(QRectF(chemin[0].x() - 10, chemin[0].y() - 10, 20, 20))
            pt.end()
            self._img_carte = img
            self.carte.setPixmap(QPixmap.fromImage(img).scaled(self.carte.width(), self.carte.height(), Qt.KeepAspectRatio,
                                                               Qt.SmoothTransformation))
            if err:
                self.t_info.setText(self.t_info.text() + " (fond de carte IGN indisponible hors connexion)")

        lancer(self, G.image_emprise, "plan", *bb, 1200, rappel=fini)

    def _itineraire(self):
        dep = self._depart()
        pts = [(x["lat"], x["lon"]) for x in self._tournee if x["lat"]]
        if not dep or not pts:
            QMessageBox.information(self, "PhytoQuant", "Calculez d'abord la tournée.")
            return
        if len(pts) > 9:
            QMessageBox.information(self, "PhytoQuant", "Google Maps accepte une dizaine d'étapes : seuls les 9 premiers arrêts sont envoyés.")
        QDesktopServices.openUrl(QUrl(G.lien_itineraire([dep] + pts[:9] + [dep])))

    def _pdf_tournee(self):
        if not self._tournee:
            return
        chemin, _ = QFileDialog.getSaveFileName(self, "Feuille de tournée", f"Tournee_{dt.date.today().isoformat()}.pdf", "PDF (*.pdf)")
        if not chemin:
            return
        lignes = []
        for i, x in enumerate(self._tournee, 1):
            ins = self.parc.installation(x["id"])
            F = FILIERES.get(ins["filiere"] or "", {})
            lignes.append(f"<tr><td>{i}</td><td><b>{E(ins['client'] or '')}</b><br>{E(ins['adresse'] or '')} {E(ins['commune'] or '')}"
                          f"<br>{E(ins['telephone'] or '')}</td><td>{E(F.get('nom', ins['filiere'] or ''))}</td><td>{E(x['type'])}</td>"
                          f"<td>{x['date'].strftime('%d/%m/%Y')}</td><td>&nbsp;</td></tr>")
        doc = QTextDocument()
        img_html = ""
        if getattr(self, "_img_carte", None) is not None:
            doc.addResource(QTextDocument.ImageResource, QUrl("carte.png"), self._img_carte)
            img_html = "<p><img src='carte.png' width='600'></p>"
        doc.setHtml(f"<h2 style='color:#2E6A57'>Tournée d'entretien du {dt.date.today().strftime('%d/%m/%Y')}</h2>"
                    f"<p>{E(self.t_info.text())}</p>{img_html}<table width='100%' cellpadding='5' cellspacing='0' border='1'>"
                    "<tr><th>#</th><th>Client</th><th>Filière</th><th>Intervention</th><th>Échéance</th><th>Fait / remarques</th></tr>"
                    + "".join(lignes) + "</table>")
        pr = QPrinter(QPrinter.HighResolution)
        pr.setOutputFormat(QPrinter.PdfFormat)
        pr.setPageSize(QPageSize(QPageSize.A4))
        pr.setOutputFileName(chemin if chemin.lower().endswith(".pdf") else chemin + ".pdf")
        doc.print_(pr)
        QDesktopServices.openUrl(QUrl.fromLocalFile(chemin))

    # ================================================================ analyses
    def _tab_analyses(self):
        w = QWidget()
        v = QVBoxLayout(w)
        hb = QHBoxLayout()
        for lib, f, sec in [("Ajouter une analyse à l'installation sélectionnée", self._ajouter_analyse, False),
                            ("Supprimer", self._supprimer_analyse, True), ("Exporter pour AquaSol (CSV)…", self._export_aquasol, True)]:
            b = QPushButton(lib)
            if sec:
                b.setObjectName("secondaire")
            b.clicked.connect(f)
            hb.addWidget(b)
        hb.addStretch(1)
        v.addLayout(hb)
        self.t_ana = _t(["Date", "Client", "Commune", "Point", "DBO5", "DCO", "MES", "NTK", "NH4", "Pt", "pH", "Labo"], (1,))
        v.addWidget(self.t_ana, 1)
        self.l_normes = QLabel()
        self.l_normes.setObjectName("sousTitre")
        v.addWidget(self.l_normes)
        self.onglets.addTab(w, "Analyses")
        self.onglets.currentChanged.connect(lambda i: self._maj_analyses() if self.onglets.tabText(i).startswith("Analyses") else None)

    def _maj_analyses(self):
        N = {k.lower(): float(v) for k, v in self.reglages.get("analyses", {}).items()}
        self.l_normes.setText("En rouge : valeur au-dessus du seuil des réglages (" +
                              ", ".join(f"{k.upper()} {fr(v, 0)} mg/L" for k, v in N.items()) + ").")
        t = self.t_ana
        t.setRowCount(0)
        self._aids = []
        for a in self.parc.analyses():
            i = t.rowCount()
            t.insertRow(i)
            self._aids.append(a["id"])
            vals = [_fr_date(a["date"]), a["client"] or "", a["commune"] or "", a["point"] or ""]
            for k in ("dbo5", "dco", "mes", "ntk", "nh4", "pt", "ph"):
                vals.append("" if a[k] is None else fr(a[k], 1))
            vals.append(a["labo"] or "")
            for j, val in enumerate(vals):
                it = QTableWidgetItem(val)
                k = ["", "", "", "", "dbo5", "dco", "mes", "ntk", "nh4", "pt", "ph", ""][j]
                if k in N and a[k] is not None and a[k] > N[k]:
                    it.setForeground(QColor("#A33B2B"))
                    f = it.font()
                    f.setBold(True)
                    it.setFont(f)
                t.setItem(i, j, it)

    def _ajouter_analyse(self):
        if not self.iid:
            QMessageBox.information(self, "PhytoQuant", "Sélectionnez d'abord l'installation dans l'onglet Installations.")
            return
        d = QDialog(self)
        d.setWindowTitle("Nouvelle analyse")
        f = QFormLayout(d)
        date = QDateEdit()
        date.setCalendarPopup(True)
        date.setDate(QDate.currentDate())
        f.addRow("Date", date)
        point = QComboBox()
        point.setEditable(True)
        point.addItems(["Sortie de traitement", "Entrée", "Sortie 1er étage", "Milieu récepteur"])
        f.addRow("Point de prélèvement", point)
        champs = {}
        for k, lib in [("dbo5", "DBO5 (mg/L)"), ("dco", "DCO (mg/L)"), ("mes", "MES (mg/L)"), ("ntk", "NTK (mg/L)"),
                       ("nh4", "NH4 (mg/L)"), ("pt", "Pt (mg/L)"), ("ph", "pH")]:
            s = QDoubleSpinBox()
            s.setRange(-1, 100000)
            s.setValue(-1)
            s.setSpecialValueText("non mesuré")
            s.setButtonSymbols(QAbstractSpinBox.NoButtons)
            champs[k] = s
            f.addRow(lib, s)
        labo = QLineEdit()
        f.addRow("Laboratoire", labo)
        com = QLineEdit()
        f.addRow("Commentaire", com)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(d.accept)
        bb.rejected.connect(d.reject)
        f.addRow(bb)
        if d.exec():
            vals = {k: (s.value() if s.value() >= 0 else None) for k, s in champs.items()}
            vals.update(date=date.date().toString("yyyy-MM-dd"), point=point.currentText(), labo=labo.text(), commentaire=com.text())
            self.parc.ajouter_analyse(self.iid, vals)
            self.onglets.setCurrentIndex(self.onglets.count() - 2)
            self._maj_analyses()

    def _supprimer_analyse(self):
        i = self.t_ana.currentRow()
        if 0 <= i < len(getattr(self, "_aids", [])):
            self.parc.supprimer_analyse(self._aids[i])
            self._maj_analyses()

    def _export_aquasol(self):
        chemin, _ = QFileDialog.getSaveFileName(self, "Export des analyses", "analyses_pour_AquaSol.csv", "CSV (*.csv)")
        if not chemin:
            return
        unites = {"dbo5": "mg/L", "dco": "mg/L", "mes": "mg/L", "ntk": "mg/L", "nh4": "mg/L", "pt": "mg/L", "ph": ""}
        with open(chemin, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["Chantier", "Commune", "Date", "Point de prélèvement", "Paramètre", "Valeur", "Unité", "Laboratoire"])
            for a in self.parc.analyses():
                for k, u in unites.items():
                    if a[k] is not None:
                        w.writerow([a["client"], a["commune"], a["date"], a["point"], k.upper(), str(a[k]).replace(".", ","), u, a["labo"]])
        QMessageBox.information(self, "PhytoQuant", "Analyses exportées (une ligne par paramètre).")

    # ================================================================ mode terrain
    def _tab_terrain(self):
        w = QWidget()
        h = QHBoxLayout(w)
        g = QVBoxLayout()
        aide = QLabel("Ouvrez le mode terrain, puis scannez le QR code avec le téléphone (connecté au même Wi-Fi que l'ordinateur). "
                      "Le formulaire s'ouvre dans le navigateur du téléphone : contrôles, photos, signature du client. "
                      "Le rapport arrive ici, en PDF, et l'intervention est ajoutée à la fiche.")
        aide.setWordWrap(True)
        aide.setObjectName("sousTitre")
        g.addWidget(aide)
        self.b_terrain = QPushButton("Ouvrir le mode terrain")
        self.b_terrain.clicked.connect(self._basculer_terrain)
        g.addWidget(self.b_terrain)
        self.qr = QLabel()
        self.qr.setAlignment(Qt.AlignCenter)
        self.qr.setMinimumSize(260, 260)
        g.addWidget(self.qr)
        self.l_adresse = QLabel()
        self.l_adresse.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.l_adresse.setWordWrap(True)
        self.l_adresse.setAlignment(Qt.AlignCenter)
        g.addWidget(self.l_adresse)
        g.addStretch(1)
        h.addLayout(g, 1)
        d = QVBoxLayout()
        d.addWidget(QLabel("<b>Rapports reçus</b>"))
        self.l_rapports = QListWidget()
        self.l_rapports.itemDoubleClicked.connect(self._ouvrir_rapport)
        d.addWidget(self.l_rapports, 1)
        b = QPushButton("Ouvrir le rapport sélectionné")
        b.setObjectName("secondaire")
        b.clicked.connect(lambda: self._ouvrir_rapport(self.l_rapports.currentItem()))
        d.addWidget(b)
        h.addLayout(d, 1)
        self.onglets.addTab(w, "Mode terrain")
        self._maj_rapports()

    def _installations_terrain(self):
        """Appelé depuis le serveur (autre fil) : connexion à la base propre à cet appel."""
        from ..engine.parc import Parc
        base = Parc(self.parc.chemin)
        try:
            ech = {}
            for e in base.echeances(60):
                ech.setdefault(e.installation_id, f"{e.type} le {e.date.strftime('%d/%m/%Y')}")
            out = []
            for ins in base.installations():
                F = FILIERES.get(ins["filiere"] or "", {})
                out.append({"id": ins["id"], "client": ins["client"], "commune": ins["commune"], "adresse": ins["adresse"],
                            "filiere_nom": F.get("nom", ins["filiere"] or ""), "eh": ins["eh"], "entretien": F.get("entretien", []),
                            "echeance": ech.get(ins["id"], "")})
        finally:
            base.fermer()
        out.sort(key=lambda x: (x["echeance"] == "", x["client"] or ""))
        return out

    def _basculer_terrain(self):
        if self.serveur:
            self.serveur.arreter()
            self.serveur = None
            self.b_terrain.setText("Ouvrir le mode terrain")
            self.qr.clear()
            self.l_adresse.setText("Mode terrain fermé.")
            return
        port = int(self.reglages.get("terrain", {}).get("port", 8765))
        try:
            s = ServeurTerrain(port, REG.dossier_utilisateur() / "rapports", self._installations_terrain,
                               lambda iid, d, dos: self._pont.rapport.emit(iid, d, dos))
            s.demarrer()
        except OSError as ex:
            QMessageBox.warning(self, "PhytoQuant", f"Impossible d'ouvrir le port {port} ({ex}). Changez le port dans Réglages.")
            return
        self.serveur = s
        self.b_terrain.setText("Fermer le mode terrain")
        url = s.adresse
        self.l_adresse.setText(f"Adresse à ouvrir sur le téléphone :<br><b>{E(url)}</b><br>Code d'accès : <b>{s.code}</b><br>"
                               "<span style='color:#5B6B64'>Sous Windows, autorisez PhytoQuant (Python) sur les réseaux privés si le pare-feu le demande.</span>")
        self.qr.setPixmap(qr_pixmap(url, 250))

    def _rapport_recu(self, iid, donnees, dossier):
        ins = self.parc.installation(iid)
        if not ins:
            return
        date = donnees.get("date") or dt.date.today().isoformat()
        typ = donnees.get("type") or "Entretien"
        desc = "; ".join(donnees.get("controles", []))
        if donnees.get("observations"):
            desc += (" — " if desc else "") + donnees["observations"]
        try:
            duree = float(str(donnees.get("duree_h") or 0).replace(",", "."))
        except ValueError:
            duree = 0.0
        xid = self.parc.ajouter_intervention(iid, date, typ if typ in ("Entretien", "Faucardage", "Curage", "Vidange", "Dépannage",
                                                                       "Mise en service") else "Autre", desc[:500], duree,
                                             donnees.get("intervenant", ""))
        rid = self.parc.ajouter_rapport(iid, date, typ, donnees, dossier, xid)
        pdf = str(Path(dossier) / f"Rapport_{(ins['client'] or 'client').replace(' ', '_')}_{date}.pdf")
        try:
            rapport_pdf(ins, donnees, Path(dossier), pdf, self.reglages)
            self.parc.definir_pdf_rapport(rid, pdf)
        except Exception:
            pass
        self._maj_rapports()
        self.maj_echeances()
        if self.iid == iid:
            self._interventions()

    def _maj_rapports(self):
        self.l_rapports.clear()
        for r in self.parc.rapports():
            it = QListWidgetItem(f"{_fr_date(r['date'])} · {r['type']} · {r['client'] or ''} ({r['commune'] or ''})")
            it.setData(Qt.UserRole, r["pdf"] or r["dossier"])
            self.l_rapports.addItem(it)

    def _ouvrir_rapport(self, it):
        if it and it.data(Qt.UserRole):
            QDesktopServices.openUrl(QUrl.fromLocalFile(it.data(Qt.UserRole)))

    def fermer(self):
        if self.serveur:
            self.serveur.arreter()


def qr_pixmap(texte: str, taille: int) -> QPixmap:
    try:
        import qrcode
        q = qrcode.QRCode(border=2)
        q.add_data(texte)
        q.make(fit=True)
        m = q.get_matrix()
    except Exception:
        pm = QPixmap(taille, taille)
        pm.fill(Qt.white)
        return pm
    n = len(m)
    k = max(1, taille // n)
    img = QImage(n * k, n * k, QImage.Format_RGB32)
    img.fill(Qt.white)
    p = QPainter(img)
    for y, row in enumerate(m):
        for x, v in enumerate(row):
            if v:
                p.fillRect(x * k, y * k, k, k, Qt.black)
    p.end()
    return QPixmap.fromImage(img)


def rapport_pdf(ins, d: dict, dossier: Path, chemin: str, reg: dict):
    doc = QTextDocument()
    imgs = ""
    for i, ph in enumerate(d.get("photos", [])):
        img = QImage(str(dossier / ph))
        if img.isNull():
            continue
        if img.width() > 1400:
            img = img.scaledToWidth(1400, Qt.SmoothTransformation)
        doc.addResource(QTextDocument.ImageResource, QUrl(f"photo{i}.png"), img)
        imgs += f"<img src='photo{i}.png' width='300'> "
    sig = ""
    if d.get("signature") and (dossier / d["signature"]).exists():
        doc.addResource(QTextDocument.ImageResource, QUrl("sig.png"), QImage(str(dossier / d["signature"])))
        sig = "<img src='sig.png' width='260'>"
    F = FILIERES.get(ins["filiere"] or "", {})
    ent = reg.get("entreprise", {})
    cks = "".join(f"<li>{E(c)}</li>" for c in d.get("controles", [])) or "<li>—</li>"
    doc.setHtml(f"""<p><b style='font-size:14pt;color:#2E6A57'>{E(ent.get('nom', ''))}</b><br>{E(ent.get('secteur', ''))}</p>
<h2 style='color:#2E6A57'>Rapport d'intervention — {E(d.get('type', ''))}</h2>
<table cellpadding='4'><tr><td>Client</td><td><b>{E(ins['client'] or '')}</b></td></tr>
<tr><td>Adresse</td><td>{E(ins['adresse'] or '')} {E(ins['commune'] or '')}</td></tr>
<tr><td>Installation</td><td>{E(F.get('nom', ins['filiere'] or ''))} — {E(str(ins['eh'] or ''))} EH</td></tr>
<tr><td>Date</td><td>{E(_fr_date(d.get('date', '')))}</td></tr><tr><td>Intervenant</td><td>{E(d.get('intervenant', ''))}</td></tr>
<tr><td>Durée</td><td>{E(str(d.get('duree_h', '')))} h</td></tr>
<tr><td>Dépôt sur le filtre</td><td>{E(str(d.get('depot_cm', '') or '—'))} cm</td></tr></table>
<h3>Contrôles réalisés</h3><ul>{cks}</ul>
<h3>Observations</h3><p>{E(d.get('observations', '') or '—')}</p>
<h3>Suite à prévoir</h3><p>{E(d.get('suite', '') or '—')}</p>
<h3>Photos</h3><p>{imgs or '—'}</p>
<h3>Signature du client</h3><p>{E(d.get('signataire', ''))}<br>{sig or '—'}</p>""")
    pr = QPrinter(QPrinter.HighResolution)
    pr.setOutputFormat(QPrinter.PdfFormat)
    pr.setPageSize(QPageSize(QPageSize.A4))
    pr.setOutputFileName(chemin)
    doc.print_(pr)

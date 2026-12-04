"""Marchés publics : BPU, DQE, DPGF (Excel) et mémoire technique (Word), plus l'export vers Everwin."""
from __future__ import annotations

import csv
import datetime as dt
from typing import Dict, List, Optional

from .calcul import Resultat, fr, EXUTOIRES, PERMEABILITES
from .chiffrage import Chiffrage

# ----------------------------------------------------------------------------- nombres en lettres
_U = ["zéro", "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf", "dix", "onze", "douze",
      "treize", "quatorze", "quinze", "seize", "dix-sept", "dix-huit", "dix-neuf"]
_D = {2: "vingt", 3: "trente", 4: "quarante", 5: "cinquante", 6: "soixante"}


def _moins_de_100(n: int) -> str:
    if n < 20:
        return _U[n]
    d, u = divmod(n, 10)
    if d in (7, 9):
        base = "soixante" if d == 7 else "quatre-vingt"
        reste = 10 + u
        if d == 7 and u == 1:
            return "soixante-et-onze"
        return f"{base}-{_U[reste]}"
    if d == 8:
        return "quatre-vingts" if u == 0 else f"quatre-vingt-{_U[u]}"
    if u == 0:
        return _D[d]
    if u == 1:
        return f"{_D[d]}-et-un"
    return f"{_D[d]}-{_U[u]}"


def _moins_de_1000(n: int) -> str:
    c, r = divmod(n, 100)
    if c == 0:
        return _moins_de_100(r)
    tete = "cent" if c == 1 else f"{_U[c]}-cent" + ("s" if r == 0 else "")
    return tete if r == 0 else f"{tete}-{_moins_de_100(r)}"


def en_lettres(n: int) -> str:
    """Orthographe rectifiée (traits d'union partout)."""
    if n == 0:
        return "zéro"
    morceaux = []
    for valeur, nom in ((1_000_000_000, "milliard"), (1_000_000, "million"), (1000, "mille")):
        q, n = divmod(n, valeur)
        if q:
            if nom == "mille":
                m = _moins_de_1000(q)
                if m.endswith("cents") or m.endswith("vingts"):
                    m = m[:-1]
                morceaux.append("mille" if q == 1 else f"{m}-mille")
            else:
                morceaux.append(f"{_moins_de_1000(q)}-{nom}{'s' if q > 1 else ''}")
    if n:
        morceaux.append(_moins_de_1000(n))
    return "-".join(morceaux)


def euros_en_lettres(x: float) -> str:
    c = int(round(x * 100))
    e, cts = divmod(c, 100)
    t = f"{en_lettres(e)} {'d’euros' if e and e % 1_000_000 == 0 else ('euros' if e > 1 else 'euro')}"
    if cts:
        t += f" et {en_lettres(cts)} centime{'s' if cts > 1 else ''}"
    return t[0].upper() + t[1:]


# ----------------------------------------------------------------------------- BPU / DQE / DPGF
def postes(ch: Chiffrage) -> List[tuple]:
    """[(numéro, lot, désignation, spécification, unité, quantité, PU HT, total HT)]"""
    out = []
    for i, (lot, ls) in enumerate(ch.lignes_devis(), 1):
        for j, (des, spec, q, u, pu, tot) in enumerate(ls, 1):
            out.append((f"{i}.{j}", lot, des, spec, u, q, round(pu, 2), round(tot, 2)))
    return out


def exporter_marches(r: Resultat, ch: Chiffrage, reg: dict, chemin: str) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    vert = "2E6A57"
    wb = Workbook()
    entete_fill = PatternFill("solid", fgColor=vert)
    sec_fill = PatternFill("solid", fgColor="E6EFEA")
    fin = Side(style="thin", color="999999")
    bord = Border(left=fin, right=fin, top=fin, bottom=fin)
    p = r.p
    ent = reg.get("entreprise", {})
    titre_op = f"Assainissement — {r.filiere['nom']} — {r.modele} EH" + (f" — {p.commune}" if p.commune else "")
    P = postes(ch)

    def tete(ws, titre, cols, larg):
        ws["A1"] = titre
        ws["A1"].font = Font(bold=True, size=14, color=vert)
        ws["A2"] = titre_op
        ws["A3"] = f"Candidat : {ent.get('nom', '')}" + (f" — SIRET {ent['siret']}" if ent.get("siret") else "")
        for j, c in enumerate(cols, 1):
            x = ws.cell(5, j, c)
            x.font = Font(bold=True, color="FFFFFF")
            x.fill = entete_fill
            x.alignment = Alignment(wrap_text=True, vertical="center")
            x.border = bord
            ws.column_dimensions[chr(64 + j)].width = larg[j - 1]
        ws.freeze_panes = "A6"

    # BPU
    ws = wb.active
    ws.title = "BPU"
    tete(ws, "Bordereau des prix unitaires (BPU)", ["N° prix", "Désignation", "Unité", "Prix unitaire HT (chiffres)", "Prix unitaire HT (lettres)"],
         [9, 60, 8, 16, 60])
    li = 6
    lot_prec = None
    for num, lot, des, spec, u, q, pu, tot in P:
        if lot != lot_prec:
            ws.cell(li, 2, lot.upper()).font = Font(bold=True, color=vert)
            for j in range(1, 6):
                ws.cell(li, j).fill = sec_fill
            li += 1
            lot_prec = lot
        vals = [num, des + (f"\n{spec}" if spec else ""), u, pu, euros_en_lettres(pu)]
        for j, v in enumerate(vals, 1):
            c = ws.cell(li, j, v)
            c.border = bord
            c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.cell(li, 4).number_format = '#,##0.00 "€"'
        li += 1

    # DQE
    ws = wb.create_sheet("DQE")
    tete(ws, "Détail quantitatif estimatif (DQE)", ["N° prix", "Désignation", "Unité", "Quantité", "PU HT", "Montant HT"],
         [9, 60, 8, 12, 14, 16])
    li = 6
    for num, lot, des, spec, u, q, pu, tot in P:
        for j, v in enumerate([num, des, u, round(q, 2), pu, None], 1):
            c = ws.cell(li, j, v)
            c.border = bord
        ws.cell(li, 6, f"=D{li}*E{li}").border = bord
        for j in (5, 6):
            ws.cell(li, j).number_format = '#,##0.00 "€"'
        li += 1
    for lib, f in [("Total HT", f"=SUM(F6:F{li - 1})"), (f"TVA {fr(ch.tva_taux, 1)} %", f"=F{li}*{ch.tva_taux / 100}"),
                   ("Total TTC", f"=F{li}+F{li + 1}")]:
        ws.cell(li, 5, lib).font = Font(bold=True)
        c = ws.cell(li, 6, f)
        c.font = Font(bold=True)
        c.number_format = '#,##0.00 "€"'
        li += 1

    # DPGF
    ws = wb.create_sheet("DPGF")
    tete(ws, "Décomposition du prix global et forfaitaire (DPGF)", ["Poste", "Désignation", "Unité", "Quantité indicative", "PU HT", "Montant HT"],
         [9, 60, 8, 14, 14, 16])
    li = 6
    sous_totaux = []
    for i, (lot, ls) in enumerate(ch.lignes_devis(), 1):
        ws.cell(li, 1, str(i)).font = Font(bold=True)
        ws.cell(li, 2, lot.upper()).font = Font(bold=True, color=vert)
        for j in range(1, 7):
            ws.cell(li, j).fill = sec_fill
        debut = li + 1
        li += 1
        for j, (des, spec, q, u, pu, tot) in enumerate(ls, 1):
            for k, v in enumerate([f"{i}.{j}", des, u, round(q, 2), round(pu, 2), f"=D{li}*E{li}"], 1):
                c = ws.cell(li, k, v)
                c.border = bord
            for k in (5, 6):
                ws.cell(li, k).number_format = '#,##0.00 "€"'
            li += 1
        ws.cell(li, 5, f"Sous-total {i}").font = Font(italic=True)
        c = ws.cell(li, 6, f"=SUM(F{debut}:F{li - 1})")
        c.number_format = '#,##0.00 "€"'
        c.font = Font(italic=True, bold=True)
        sous_totaux.append(f"F{li}")
        li += 2
    for lib, f in [("Prix global et forfaitaire HT", "=" + "+".join(sous_totaux) if sous_totaux else "0"),
                   (f"TVA {fr(ch.tva_taux, 1)} %", f"=F{li}*{ch.tva_taux / 100}"), ("Total TTC", f"=F{li}+F{li + 1}")]:
        ws.cell(li, 5, lib).font = Font(bold=True)
        c = ws.cell(li, 6, f)
        c.font = Font(bold=True)
        c.number_format = '#,##0.00 "€"'
        li += 1
    wb.save(chemin)


# ----------------------------------------------------------------------------- mémoire technique
SECTIONS_MEMOIRE = [
    ("comprehension", "1. Compréhension du projet"),
    ("moyens_humains", "2. Moyens humains"),
    ("moyens_materiels", "3. Moyens matériels"),
    ("methodologie", "4. Méthodologie d'exécution"),
    ("planning", "5. Planning prévisionnel"),
    ("qualite", "6. Qualité, contrôles et réception"),
    ("environnement", "7. Environnement, sécurité et gestion des déchets"),
    ("entretien", "8. Exploitation, entretien et service après-vente"),
]


def donnees_projet(r: Resultat, ch: Optional[Chiffrage], reg: dict) -> str:
    p, F = r.p, r.filiere
    ent = reg.get("entreprise", {})
    l = [f"Entreprise : {ent.get('nom', '')} ({ent.get('secteur', '')}), {ent.get('cp_ville', '')}",
         f"Opération : {p.client or 'maître d’ouvrage'} — {p.adresse} {p.commune}",
         f"Filière : {F['nom']} — {F.get('description', '')}",
         f"Capacité : {r.modele} EH ; référence : {F.get('source', '')}",
         f"Ouvrages : " + "; ".join(f"{u.nom} {fr(u.w)} × {fr(u.L)} m" for u in r.unites),
         f"Surface de traitement : {fr(r.surface_traitement, 1)} m² ; déblais {fr(r.deblais_m3, 0)} m³ ; granulats {fr(r.granulats_t, 0)} t",
         f"Exutoire : {EXUTOIRES.get(p.exutoire, p.exutoire)} ; perméabilité retenue : {PERMEABILITES[p.perm][0]}",
         "Entretien : " + "; ".join(F.get("entretien", []))]
    if ch:
        l.append(f"Équipe : {ch.effectif} personnes ; durée estimée {fr(ch.jours, 1)} jours ; {fr(ch.heures, 0)} heures")
        l.append("Phases : " + "; ".join(f"{ph.lot} {fr(ph.jours, 1)} j" for ph in ch.planning))
        l.append("Matériel : " + "; ".join(f"{x.nom} ({fr(x.jours, 1)} j)" for x in ch.locations))
    if r.segments:
        l.append("Liaisons : " + "; ".join(f"{s.de} → {s.vers} {fr(s.longueur, 1)} m" + (" (relevage)" if s.refoulement else "")
                                          for s in r.segments))
    return "\n".join(l)


def textes_memoire_regles(r: Resultat, ch: Optional[Chiffrage], reg: dict) -> Dict[str, str]:
    """Rédaction sans IA, à partir des données du projet (à relire et compléter)."""
    p, F = r.p, r.filiere
    ent = reg.get("entreprise", {})
    t = {}
    t["comprehension"] = (f"L'opération consiste à réaliser une installation d'assainissement de type {F['nom']} d'une capacité de "
                          f"{r.modele} EH{(' à ' + p.commune) if p.commune else ''}. {F.get('description', '')} "
                          f"La surface de traitement est de {fr(r.surface_traitement, 1)} m² pour une emprise totale d'environ "
                          f"{fr(r.emprise, 0)} m². Les eaux traitées sont dirigées vers : {EXUTOIRES.get(p.exutoire, p.exutoire).lower()}.")
    eff = ch.effectif if ch else 3
    t["moyens_humains"] = (f"Le chantier est confié au {ent.get('secteur', 'secteur Ressource en eau')} de {ent.get('nom', 'notre entreprise')}, "
                           f"qui a réalisé de nombreuses phyto-épurations. L'équipe affectée compte {eff} personnes : un chef de chantier "
                           "expérimenté en assainissement et filtres plantés, encadrant des compagnons formés à la pose des membranes, "
                           "des réseaux et des plantations. Un conducteur de travaux assure le suivi et l'interface avec le maître d'œuvre.")
    mat = "; ".join(x.nom for x in ch.locations) if ch and ch.locations else "mini-pelle, camion benne, plaque vibrante"
    t["moyens_materiels"] = f"Matériel mobilisé : {mat}. Les fournitures sont approvisionnées auprès de fournisseurs proches du chantier pour limiter les transports."
    phases = "; ".join(f"{ph.lot.lower()} ({fr(ph.jours, 1)} j)" for ph in ch.planning) if ch else ""
    t["methodologie"] = ("Implantation contradictoire des ouvrages et repérage des réseaux existants (DT-DICT), puis enchaînement des phases : "
                         f"{phases}. Les pentes des réseaux sont contrôlées au niveau laser ; les membranes sont posées sur géotextile "
                         "et contrôlées avant remplissage ; les granulats sont mis en place par couches sans compactage des massifs filtrants.")
    t["planning"] = (f"Durée prévisionnelle : {fr(ch.jours, 1)} jours ouvrés pour une équipe de {ch.effectif}, hors intempéries."
                     if ch else "Planning à préciser.")
    t["qualite"] = ("Contrôles à chaque étape : fond de fouille, étanchéité, granulométries (bons de livraison), pentes et "
                    "écoulements, essais de fonctionnement des dispositifs d'alimentation. Réception avec le maître d'ouvrage et le SPANC "
                    "ou le maître d'œuvre, remise du dossier des ouvrages exécutés et de la notice d'entretien.")
    t["environnement"] = (f"Déblais : environ {fr(r.deblais_m3, 0)} m³, réemployés sur place autant que possible ; l'excédent est évacué "
                          "vers une installation agréée. Protection des arbres et des réseaux, propreté du chantier, gestion des eaux de pluie "
                          "des fouilles. Port des équipements de protection, balisage et blindage des fouilles si nécessaire.")
    t["entretien"] = ("Entretien de la filière : " + "; ".join(F.get("entretien", [])) +
                      ". Nous proposons un contrat d'entretien et assurons le suivi de chaque installation (visites, faucardage, analyses).")
    return t


def exporter_memoire(r: Resultat, ch: Optional[Chiffrage], reg: dict, textes: Dict[str, str], chemin: str, par_ia: bool) -> None:
    from docx import Document
    from docx.shared import Pt, RGBColor
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = "Calibri"
    st.font.size = Pt(11)
    ent = reg.get("entreprise", {})
    h = doc.add_heading("Mémoire technique", 0)
    doc.add_paragraph(f"{ent.get('nom', '')} — {ent.get('secteur', '')}")
    doc.add_paragraph(f"Opération : assainissement {r.filiere['nom']}, {r.modele} EH"
                      + (f", {r.p.commune}" if r.p.commune else "") + f" — {dt.date.today().strftime('%d/%m/%Y')}")
    if par_ia:
        pz = doc.add_paragraph()
        run = pz.add_run("Texte proposé par l'IA à partir des données du projet : à relire et compléter avant envoi.")
        run.italic = True
        run.font.color.rgb = RGBColor(0x9A, 0x5B, 0x00)
    for cle, titre in SECTIONS_MEMOIRE:
        doc.add_heading(titre, 1)
        for para in (textes.get(cle) or "").split("\n"):
            if para.strip():
                doc.add_paragraph(para.strip())
        if cle == "planning" and ch:
            tb = doc.add_table(rows=1, cols=3)
            tb.style = "Light Grid Accent 1"
            for c, t in zip(tb.rows[0].cells, ["Phase", "Durée (jours)", "Jours"]):
                c.text = t
            for ph in ch.planning:
                row = tb.add_row().cells
                row[0].text = ph.lot
                row[1].text = fr(ph.jours, 1)
                row[2].text = f"J{int(ph.debut) + 1} à J{max(int(ph.debut) + 1, int(round(ph.fin)))}"
    doc.save(chemin)


# ----------------------------------------------------------------------------- Everwin
def exporter_everwin(r: Resultat, ch: Chiffrage, articles: List[dict], reg: dict, chemin: str) -> int:
    """CSV (ou Excel si .xlsx) des lignes du devis avec la référence article Everwin."""
    E = reg.get("everwin", {})
    sep = E.get("separateur", ";") or ";"
    refs = {a["code"]: (a.get("ref_everwin") or a["code"]) for a in articles}
    k = ch.coefficient
    lignes = []
    for l in ch.lignes:
        tot = l.debourse * k
        if tot <= 0:
            continue
        lignes.append({"ref": refs.get(l.code, l.code), "designation": l.designation, "quantite": round(l.quantite, 3),
                       "unite": l.unite, "pu_ht": round(tot / l.quantite, 4) if l.quantite else round(tot, 2),
                       "montant_ht": round(tot, 2), "lot": l.lot, "affaire": r.p.reference or r.p.client})
    if ch.total_locations:
        t = ch.total_locations * k
        lignes.insert(0, {"ref": "INSTALL_CHANTIER", "designation": "Installation de chantier et matériel", "quantite": 1,
                          "unite": "ens", "pu_ht": round(t, 2), "montant_ht": round(t, 2), "lot": "Installation de chantier",
                          "affaire": r.p.reference or r.p.client})
    cols = E.get("colonnes") or ["ref", "designation", "quantite", "unite", "pu_ht", "montant_ht", "lot", "affaire"]
    noms = {"ref": "Référence article", "designation": "Désignation", "quantite": "Quantité", "unite": "Unité",
            "pu_ht": "PU HT", "montant_ht": "Montant HT", "lot": "Lot", "affaire": "Affaire"}
    if chemin.lower().endswith(".xlsx"):
        from openpyxl import Workbook
        wb = Workbook()
        ws = wb.active
        ws.title = "Devis Everwin"
        ws.append([noms.get(c, c) for c in cols])
        for l in lignes:
            ws.append([l.get(c) for c in cols])
        wb.save(chemin)
    else:
        with open(chemin, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f, delimiter=sep)
            w.writerow([noms.get(c, c) for c in cols])
            for l in lignes:
                w.writerow([str(l.get(c)).replace(".", ",") if isinstance(l.get(c), float) else l.get(c) for c in cols])
    return len(lignes)

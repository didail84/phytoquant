"""Exports : Excel, texte tabulé, et pages HTML converties en PDF (quantitatif, devis, dossier SPANC, bons de commande)."""
from __future__ import annotations

import datetime as dt
import html
from typing import Optional

from .calcul import Resultat, LIBELLE_ORIGINE, HYPOTHESES, PERMEABILITES, EXUTOIRES, fr
from .chiffrage import Chiffrage

VERT = "#2E6A57"
E = html.escape


def euros(x: float) -> str:
    return fr(x, 2) + " €"


def texte_tabule(r: Resultat) -> str:
    lignes = ["Désignation\tSpécification\tQuantité\tUnité\tOrigine"]
    for titre, ls in r.sections:
        lignes.append(titre.upper())
        for l in ls:
            q = f"{l.quantite:.{l.decimales}f}".replace(".", ",")
            lignes.append("\t".join([l.designation.strip(), l.specification, q, l.unite, LIBELLE_ORIGINE[l.origine]]))
    return "\n".join(lignes)


def entete_projet(r: Resultat):
    p = r.p
    return [
        ("Client", p.client or "—"), ("Adresse", " ".join(x for x in [p.adresse, p.commune] if x) or "—"),
        ("Référence", p.reference or "—"), ("Filière", r.filiere["nom"]),
        ("Modèle / capacité", f"{r.modele} EH (demandé : {p.eh} EH)"),
        ("Exutoire", EXUTOIRES.get(p.exutoire, p.exutoire) if r.famille not in ("fte_epandage", "fte_tertre") else "Infiltration dans le sol"),
        ("Perméabilité", PERMEABILITES[p.perm][0]), ("Date", dt.date.today().strftime("%d/%m/%Y")),
    ]


# ----------------------------------------------------------------------------- Excel
def vers_excel(r: Resultat, chemin: str, ch: Optional[Chiffrage] = None) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter

    v = "2E6A57"
    wb = Workbook()
    fin = Side(style="thin", color="D3DCD7")
    head_fill = PatternFill("solid", fgColor=v)
    sec_fill = PatternFill("solid", fgColor="E6EFEA")

    def entete(ws, cols, ligne, larg):
        for j, t in enumerate(cols, 1):
            c = ws.cell(ligne, j, t)
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = head_fill
        for j, w in enumerate(larg, 1):
            ws.column_dimensions[get_column_letter(j)].width = w
        ws.freeze_panes = ws.cell(ligne + 1, 1)

    def titre(ws, t):
        ws["A1"] = t
        ws["A1"].font = Font(size=16, bold=True, color=v)

    ws = wb.active
    ws.title = "Quantitatif"
    titre(ws, "PhytoQuant — Quantitatif")
    li = 3
    for k, val in entete_projet(r):
        ws.cell(li, 1, k).font = Font(bold=True, color="5B6B64")
        ws.cell(li, 2, val)
        li += 1
    li += 1
    entete(ws, ["Désignation", "Spécification", "Quantité", "Unité", "Origine", "Code article"], li, [48, 64, 13, 8, 13, 16])
    li += 1
    couleurs = {"agrement": "E1F1E6", "dtu": "E0EAF5", "calcul": "ECEFED", "confirmer": "FBEBD2", "info": "ECEFED"}
    for t, ls in r.sections:
        for j in range(1, 7):
            ws.cell(li, j).fill = sec_fill
        ws.cell(li, 1, t.upper()).font = Font(bold=True, color=v)
        li += 1
        for l in ls:
            ws.cell(li, 1, l.designation.strip())
            ws.cell(li, 2, l.specification).font = Font(color="5B6B64")
            q = ws.cell(li, 3, round(l.quantite, l.decimales))
            q.number_format = "#,##0" if l.decimales == 0 else "#,##0." + "0" * l.decimales
            ws.cell(li, 4, l.unite)
            o = ws.cell(li, 5, LIBELLE_ORIGINE[l.origine])
            o.fill = PatternFill("solid", fgColor=couleurs[l.origine])
            ws.cell(li, 6, l.code or "")
            for j in range(1, 7):
                ws.cell(li, j).border = Border(bottom=fin)
            li += 1

    if ch:
        ws = wb.create_sheet("Chiffrage")
        titre(ws, "Chiffrage — déboursé sec et prix de vente")
        entete(ws, ["Lot", "Désignation", "Qté posée", "Unité", "Qté commandée", "Conditionnement", "Fournisseur",
                    "PU achat HT", "Fournitures", "Heures", "Main-d'œuvre", "Matériel", "Déboursé sec"], 3,
               [18, 44, 11, 7, 13, 18, 22, 11, 12, 9, 13, 10, 13])
        li = 4
        for l in ch.lignes:
            vals = [l.lot, l.designation, round(l.quantite, 2), l.unite, round(l.q_commande, 2), l.conditionnement,
                    l.fournisseur, l.prix_achat, round(l.fournitures, 2), round(l.heures, 2), round(l.main_oeuvre, 2),
                    round(l.materiel, 2), round(l.debourse, 2)]
            for j, x in enumerate(vals, 1):
                c = ws.cell(li, j, x)
                if j >= 8:
                    c.number_format = "#,##0.00"
            li += 1
        for loc in ch.locations:
            ws.cell(li, 1, "Locations")
            ws.cell(li, 2, loc.nom)
            ws.cell(li, 3, loc.jours)
            ws.cell(li, 4, "j")
            ws.cell(li, 8, loc.prix_jour)
            ws.cell(li, 12, round(loc.total, 2))
            ws.cell(li, 13, round(loc.total, 2))
            li += 1
        li += 1
        for k, val in [("Fournitures", ch.fournitures), ("Main-d'œuvre", ch.main_oeuvre), ("Matériel", ch.materiel),
                       ("Locations", ch.total_locations), ("Déboursé sec", ch.debourse_sec),
                       ("Frais généraux", ch.frais_generaux), ("Marge", ch.marge), ("Prix de vente HT", ch.prix_vente_ht),
                       (f"TVA {fr(ch.tva_taux, 1)} %", ch.tva), ("Total TTC", ch.ttc)]:
            ws.cell(li, 12, k).font = Font(bold=True)
            c = ws.cell(li, 13, round(val, 2))
            c.number_format = "#,##0.00 €"
            li += 1

        ws = wb.create_sheet("Planning")
        titre(ws, f"Planning prévisionnel — {fr(ch.jours, 1)} jours, équipe de {ch.effectif}")
        entete(ws, ["Lot", "Heures", "Jours", "Début (j)", "Fin (j)"], 3, [28, 10, 10, 10, 10])
        for i, ph in enumerate(ch.planning, 4):
            for j, x in enumerate([ph.lot, round(ph.heures, 1), ph.jours, ph.debut, ph.fin], 1):
                ws.cell(i, j, x)

        ws = wb.create_sheet("Bons de commande")
        titre(ws, "Bons de commande par fournisseur")
        entete(ws, ["Fournisseur", "Code", "Désignation", "Quantité", "Unité", "Conditionnement", "PU HT", "Total HT"], 3,
               [24, 16, 46, 11, 7, 18, 10, 12])
        li = 4
        for four, ls in ch.par_fournisseur().items():
            ws.cell(li, 1, four).font = Font(bold=True, color=v)
            li += 1
            for l in ls:
                for j, x in enumerate(["", l.code, l.designation, round(l.q_commande, 2), l.unite, l.conditionnement,
                                       l.prix_achat, round(l.fournitures, 2)], 1):
                    ws.cell(li, j, x)
                li += 1
            li += 1

    if r.segments:
        ws = wb.create_sheet("Profil en long")
        titre(ws, "Liaisons et altimétrie")
        entete(ws, ["De", "Vers", "Longueur (m)", "Pente (%)", "Fil d'eau départ", "Fil d'eau arrivée", "Marge (m)", "Mode"], 3,
               [24, 24, 12, 10, 14, 14, 11, 20])
        for i, s in enumerate(r.segments, 4):
            for j, x in enumerate([s.de, s.vers, round(s.longueur, 2), s.pente, round(s.z_depart, 2), round(s.z_arrivee, 2),
                                   round(s.marge, 2), f"Relevage HMT {fr(s.hmt, 1)} m" if s.refoulement else "Gravitaire"], 1):
                ws.cell(i, j, x)
    if r.controles:
        ws = wb.create_sheet("Distances")
        titre(ws, "Distances réglementaires")
        entete(ws, ["Règle", "Objets", "Mesure (m)", "Minimum (m)", "Conforme"], 3, [60, 36, 12, 12, 10])
        for i, c in enumerate(r.controles, 4):
            for j, x in enumerate([c.texte, c.objet, round(c.mesure, 2), c.minimum, "oui" if c.ok else "NON"], 1):
                ws.cell(i, j, x)

    ws = wb.create_sheet("Paramètres")
    titre(ws, "Paramètres de calcul")
    for i, (k, val) in enumerate(r.p.to_dict().items(), 3):
        if k == "plan":
            continue
        ws.cell(i, 1, k)
        ws.cell(i, 2, str(val) if isinstance(val, (dict, list)) else val)
    ws.column_dimensions["A"].width = 20
    ws.column_dimensions["B"].width = 40

    ws = wb.create_sheet("Hypothèses")
    titre(ws, "Hypothèses et sources")
    ws.cell(3, 1, "Source filière : " + r.filiere.get("source", ""))
    for i, h in enumerate(HYPOTHESES, 5):
        ws.cell(i, 1, "• " + h).alignment = Alignment(wrap_text=True, vertical="top")
    for i, (niv, m) in enumerate(r.alertes, 6 + len(HYPOTHESES)):
        ws.cell(i, 1, f"[{niv.upper()}] {m}").alignment = Alignment(wrap_text=True)
    ws.column_dimensions["A"].width = 120
    wb.save(chemin)


# ----------------------------------------------------------------------------- HTML commun
CSS = f"""
body{{font-family:'Helvetica Neue',Arial,sans-serif;color:#18231F;font-size:9.5pt}}
h1{{color:{VERT};font-size:17pt;margin:0}}
h2{{color:{VERT};font-size:12pt;margin:14pt 0 4pt 0}}
table{{border-collapse:collapse;width:100%}}
td,th{{border-bottom:1px solid #D3DCD7;vertical-align:top}}
th{{background:{VERT};color:white;text-align:left;font-size:8.5pt}}
td.sec{{background:#E6EFEA;color:{VERT};font-weight:bold}}
td.q{{text-align:right;white-space:nowrap}}
td.sp{{color:#5B6B64}}
.k{{color:#5B6B64}}
.ok{{color:#2E7D4F;font-weight:bold}}
.non{{color:#A33B2B;font-weight:bold}}
.tot td{{font-weight:bold}}
"""


def _doc(corps: str) -> str:
    corps = corps.replace("<table>", "<table width='100%' cellspacing='0' cellpadding='5'>")
    return f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{corps}</body></html>"


def _entete_entreprise(reg: dict, logo_src: Optional[str]) -> str:
    e = reg.get("entreprise", {})
    lignes = [E(x) for x in [e.get("secteur", ""), e.get("adresse", ""), e.get("cp_ville", ""),
                             ("Tél. " + e["telephone"]) if e.get("telephone") else "", e.get("email", ""),
                             ("SIRET " + e["siret"]) if e.get("siret") else ""] if x]
    bloc = f"<b style='font-size:14pt;color:{VERT}'>{E(e.get('nom', ''))}</b><br>{'<br>'.join(lignes)}"
    if logo_src:
        return (f"<table><tr><td width='18%' style='border:none'><img src='{logo_src}' height='60'></td>"
                f"<td style='border:none'>{bloc}</td></tr></table>")
    return f"<p>{bloc}</p>"


def _table_kv(items, cols=2) -> str:
    h = ["<table>"]
    for i in range(0, len(items), cols):
        h.append("<tr>" + "".join(f"<td class='k'>{E(k)}</td><td><b>{E(str(v))}</b></td>" for k, v in items[i:i + cols]) + "</tr>")
    h.append("</table>")
    return "".join(h)


def _table_quantitatif(r: Resultat) -> str:
    h = ["<table><tr><th>Désignation</th><th>Spécification</th><th>Qté</th><th>Unité</th><th>Origine</th></tr>"]
    for t, ls in r.sections:
        h.append(f"<tr><td class='sec' colspan='5'>{E(t.upper())}</td></tr>")
        for l in ls:
            h.append(f"<tr><td>{E(l.designation.strip())}</td><td class='sp'>{E(l.specification)}</td>"
                     f"<td class='q'>{fr(l.quantite, l.decimales)}</td><td>{E(l.unite)}</td><td>{E(LIBELLE_ORIGINE[l.origine])}</td></tr>")
    h.append("</table>")
    return "".join(h)


def _table_segments(r: Resultat) -> str:
    h = ["<table><tr><th>De</th><th>Vers</th><th>Longueur</th><th>Pente</th><th>Fil d'eau départ</th><th>Fil d'eau arrivée</th><th>Mode</th></tr>"]
    for s in r.segments:
        mode = f"<span class='non'>Relevage, HMT ≈ {fr(s.hmt, 1)} m</span>" if s.refoulement else "<span class='ok'>Gravitaire</span>"
        h.append(f"<tr><td>{E(s.de)}</td><td>{E(s.vers)}</td><td class='q'>{fr(s.longueur, 1)} m</td><td class='q'>{fr(s.pente, 1)} %</td>"
                 f"<td class='q'>{fr(s.z_depart)}</td><td class='q'>{fr(s.z_arrivee)}</td><td>{mode}</td></tr>")
    h.append("</table>")
    return "".join(h)


def _table_controles(r: Resultat) -> str:
    if not r.controles:
        return "<p class='k'>Placez les ouvrages, arbres, limites et captages sur le plan pour vérifier les distances.</p>"
    h = ["<table><tr><th>Règle</th><th>Objets</th><th>Mesure</th><th>Minimum</th><th></th></tr>"]
    for c in r.controles:
        st = "<span class='ok'>Conforme</span>" if c.ok else "<span class='non'>Non conforme</span>"
        h.append(f"<tr><td>{E(c.texte)}</td><td>{E(c.objet)}</td><td class='q'>{fr(c.mesure, 1)} m</td>"
                 f"<td class='q'>{fr(c.minimum, 0)} m</td><td>{st}</td></tr>")
    h.append("</table>")
    return "".join(h)


def _table_planning(ch: Chiffrage) -> str:
    h = [f"<p>Durée estimée : <b>{fr(ch.jours, 1)} jours</b> pour une équipe de {ch.effectif} ({fr(ch.heures, 0)} heures).</p>",
         "<table><tr><th>Lot</th><th>Heures</th><th>Jours</th><th>Du jour</th><th>Au jour</th></tr>"]
    for ph in ch.planning:
        h.append(f"<tr><td>{E(ph.lot)}</td><td class='q'>{fr(ph.heures, 1)}</td><td class='q'>{fr(ph.jours, 1)}</td>"
                 f"<td class='q'>{fr(ph.debut, 1)}</td><td class='q'>{fr(ph.fin, 1)}</td></tr>")
    h.append("</table>")
    return "".join(h)


# ----------------------------------------------------------------------------- documents
def html_rapport(r: Resultat, plan_src: Optional[str], ch: Optional[Chiffrage] = None, profil_src: Optional[str] = None) -> str:
    h = ["<h1>PhytoQuant — Quantitatif de chantier</h1>", _table_kv(entete_projet(r))]
    if r.alertes:
        h.append("<h2>Points d'attention</h2><ul>" + "".join(f"<li>{E(m)}</li>" for _, m in r.alertes) + "</ul>")
    if plan_src:
        h.append(f"<h2>Plan de positionnement</h2><p><img src='{plan_src}' width='640'></p>")
    if profil_src and r.p.alti:
        h.append(f"<h2>Profil en long</h2><p><img src='{profil_src}' width='640'></p>")
    if r.segments:
        h.append("<h2>Liaisons</h2>" + _table_segments(r))
    h.append("<h2>Quantitatif</h2>" + _table_quantitatif(r))
    if ch:
        h.append("<h2>Planning prévisionnel</h2>" + _table_planning(ch))
    h.append("<h2>Hypothèses</h2><ul>" + f"<li>Source filière : {E(r.filiere.get('source', ''))}</li>" +
             "".join(f"<li>{E(x)}</li>" for x in HYPOTHESES) + "</ul>")
    return _doc("".join(h))


def html_devis(r: Resultat, ch: Chiffrage, reg: dict, numero: str, logo_src: Optional[str]) -> str:
    p = r.p
    C = reg.get("chiffrage", {})
    date = dt.date.today()
    val = date + dt.timedelta(days=int(C.get("validite_jours", 90)))
    h = [_entete_entreprise(reg, logo_src), "<br>",
         "<table><tr>"
         f"<td width='58%' style='border:none'><h1>Devis n° {E(numero)}</h1>"
         f"<span class='k'>Date : {date.strftime('%d/%m/%Y')} · Valable jusqu'au {val.strftime('%d/%m/%Y')}</span></td>"
         f"<td width='42%' style='border:1px solid #D3DCD7;padding:6pt'><b>{E(p.client or 'Client')}</b><br>{E(p.adresse)}<br>{E(p.commune)}</td>"
         "</tr></table>",
         f"<h2>Objet</h2><p>Réalisation d'une installation d'assainissement : <b>{E(r.filiere['nom'])}</b>, "
         f"capacité {r.modele} EH{(' — ' + E(p.reference)) if p.reference else ''}.</p>",
         "<table><tr><th width='56%'>Désignation</th><th width='10%'>Qté</th><th width='8%'>Unité</th>"
         "<th width='12%'>PU HT</th><th width='14%'>Total HT</th></tr>"]
    for lot, ls in ch.lignes_devis():
        st = sum(x[5] for x in ls)
        h.append(f"<tr><td class='sec' colspan='3'>{E(lot.upper())}</td><td class='sec' colspan='2' align='right'>{euros(st)}</td></tr>")
        for des, spec, q, u, pu, tot in ls:
            des = des.replace("Commande : ", "Fourniture et mise en œuvre : ")
            sp = f"<br><span class='k' style='font-size:8pt'>{E(spec)}</span>" if spec else ""
            h.append(f"<tr><td>{E(des)}{sp}</td><td class='q'>{fr(q, 2)}</td><td>&nbsp;{E(u)}</td>"
                     f"<td class='q'>{euros(pu)}</td><td class='q'>{euros(tot)}</td></tr>")
    h.append("</table><br><table width='45%' align='right' cellspacing='0' cellpadding='5'>")
    for k, v, b in [("Total HT", ch.prix_vente_ht, True), (f"TVA {fr(ch.tva_taux, 1)} %", ch.tva, False), ("Total TTC", ch.ttc, True)]:
        h.append(f"<tr{' class=tot' if b else ''}><td>{k}</td><td class='q'>{euros(v)}</td></tr>")
    h.append("</table><br clear='all'>")
    h.append(f"<h2>Conditions</h2><p>Acompte de {fr(float(C.get('acompte', 30)), 0)} % à la commande, solde à la réception des travaux. "
             f"Durée prévisionnelle des travaux : {fr(ch.jours, 1)} jour(s). Les travaux sont réalisés sous réserve de l'avis "
             "favorable du SPANC et de l'étude de sol. Terrain accessible aux engins ; évacuation des déblais comprise "
             "dans les limites du quantitatif.</p>")
    h.append("<br><table><tr><td style='border:none;width:50%'></td><td style='border:1px solid #D3DCD7;height:70pt;padding:6pt'>"
             "<b>Bon pour accord</b><br><span class='k'>Date, signature et mention « lu et approuvé »</span></td></tr></table>")
    return _doc("".join(h))


def html_dossier_spanc(r: Resultat, reg: dict, plan_src: Optional[str], profil_src: Optional[str], logo_src: Optional[str]) -> str:
    p, F = r.p, r.filiere
    h = [_entete_entreprise(reg, logo_src),
         "<h1>Dossier de demande d'installation — assainissement</h1>",
         "<p class='k'>Pièces techniques à joindre au formulaire du SPANC</p>",
         "<h2>1. Le projet</h2>", _table_kv(entete_projet(r)),
         "<h2>2. La filière retenue</h2>",
         f"<p><b>{E(F['nom'])}</b><br>Agrément / référence : {E(F.get('agrement', '—'))}<br>Source : {E(F.get('source', ''))}</p>",
         f"<p>{E(F.get('description', ''))}</p>",
         "<h2>3. Dimensionnement</h2><table><tr><th>Ouvrage</th><th>Emprise hors tout</th><th>Surface utile</th><th>Cote d'entrée / TN</th></tr>"]
    for u in r.unites:
        h.append(f"<tr><td>{E(u.nom)}</td><td>{fr(u.L)} × {fr(u.w)} m</td><td class='q'>{fr(u.surface, 1) + ' m²' if u.surface else '—'}</td>"
                 f"<td class='q'>{fr(u.z_in)} m</td></tr>")
    h.append("</table>")
    for b in r.blocs:
        h.append(f"<p><b>{E(b.nom)}</b> : {b.lits} lit(s) de {fr(b.w)} × {fr(b.L)} m ; couches : " +
                 ", ".join(f"{E(c.nom)} {E(c.granulo_court)} {fr(c.ep)} m" for c in b.couches if c.nom != "Pouzzolane") + "</p>")
    if r.ep and r.ep.n:
        h.append(f"<p><b>Épandage</b> : {r.ep.n} tranchées de {fr(r.ep.l, 1)} m (total {fr(r.ep.l_tot, 0)} m), largeur {fr(p.e_w)} m, "
                 f"profondeur {fr(p.e_d)} m, entraxe {fr(p.entr)} m ; perméabilité retenue : {E(PERMEABILITES[p.perm][0])}.</p>")
    if plan_src:
        h.append(f"<h2>4. Plan de masse</h2><p><img src='{plan_src}' width='640'></p>")
    h.append("<h2>5. Distances réglementaires</h2>" + _table_controles(r))
    if r.segments:
        h.append("<h2>6. Altimétrie et écoulement</h2>" + _table_segments(r))
        if profil_src and p.alti:
            h.append(f"<p><img src='{profil_src}' width='640'></p>")
    h.append("<h2>7. Entretien</h2><ul>" + "".join(f"<li>{E(x)}</li>" for x in F.get("entretien", [])) + "</ul>")
    h.append("<p class='k'>Document établi avec PhytoQuant à partir des données d'agrément et du NF DTU 64.1 ; "
             "à compléter par l'étude de sol et le formulaire du SPANC.</p>")
    return _doc("".join(h))


def html_bons_commande(r: Resultat, ch: Chiffrage, reg: dict, logo_src: Optional[str]) -> str:
    p = r.p
    h = []
    for i, (four, ls) in enumerate(ch.par_fournisseur().items()):
        style = " style='page-break-before:always'" if i else ""
        h.append(f"<div{style}>" + _entete_entreprise(reg, logo_src))
        h.append(f"<h1>Bon de commande — {E(four)}</h1>")
        h.append(f"<p>Chantier : <b>{E(p.client or '—')}</b>, {E(p.commune or '')} · Réf. {E(p.reference or '—')} · "
                 f"{dt.date.today().strftime('%d/%m/%Y')}</p>")
        h.append("<table><tr><th>Code</th><th>Désignation</th><th>Quantité</th><th>Unité</th><th>Conditionnement</th><th>PU HT</th><th>Total HT</th></tr>")
        tot = 0.0
        for l in ls:
            tot += l.fournitures
            h.append(f"<tr><td>{E(l.code)}</td><td>{E(l.designation)}</td><td class='q'>{fr(l.q_commande, 2)}</td><td>{E(l.unite)}</td>"
                     f"<td>{E(l.conditionnement)}</td><td class='q'>{euros(l.prix_achat)}</td><td class='q'>{euros(l.fournitures)}</td></tr>")
        h.append(f"<tr class='tot'><td colspan='6'>Total HT</td><td class='q'>{euros(tot)}</td></tr></table>")
        h.append("<p class='k'>Adresse de livraison : chantier ci-dessus. Merci de confirmer le délai de livraison.</p></div>")
    if not h:
        h.append("<p>Aucune fourniture chiffrée.</p>")
    return _doc("".join(h))

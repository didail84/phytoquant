import json
import math
import os
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("PHYTOQUANT_DATA", tempfile.mkdtemp())

from phytoquant.engine.calcul import Parametres, calculer, FILIERES, recharger_filieres  # noqa: E402
from phytoquant.engine.chiffrage import chiffrer  # noqa: E402
from phytoquant.engine import reglages as REG, porchet, transport, suivi, marches, dxf, sauvegarde, terrain  # noqa: E402
from phytoquant.engine.parc import Parc, optimiser_tournee  # noqa: E402

R = REG.charger_reglages()
A = REG.charger_prix()
O = REG.charger_ouvrages()
F = REG.charger_fournisseurs()


def test_porchet_niveau_constant_exemple_fiche():
    # trou carré 0,30 m, 0,25 m d'eau, 9 L en 10 min -> ≈ 138 mm/h (fiche de référence)
    k = porchet.k_niveau_constant(9, 10, "carre", 300, 25)
    assert abs(k - 138.5) < 1
    res = porchet.analyser({"methode": "constant", "forme": "carre", "dim_mm": 300, "h_cm": 25,
                            "essais": [{"volume_l": 9, "duree_min": 10}] * 3})
    assert res.perm == "hi" and "fte_epandage" in res.filieres_conseillees


def test_porchet_peu_permeable_et_nappe():
    res = porchet.analyser({"methode": "constant", "forme": "rond", "dim_mm": 150, "h_cm": 15,
                            "essais": [{"volume_l": 0.2, "duree_min": 10}] * 3, "nappe_cm": 60})
    assert res.k_moyen < 15 and res.perm == "bad"
    assert "fte_epandage" not in res.filieres_conseillees


def test_porchet_niveau_variable():
    k = porchet.k_niveau_variable(15, 10, 10, 150)
    assert 20 < k < 200


def test_ouvrages_ajoutes_dans_devis():
    p = Parametres(ouvrages_ajoutes=[{"code": "MUR_GABION", "quantite": 12}, {"code": "CLOTURE", "quantite": 30}])
    r = calculer(p, R)
    c = chiffrer(r, A, R, O, F)
    lots = dict(c.lignes_devis())
    assert "Ouvrages complémentaires" in lots
    noms = [l[0] for l in lots["Ouvrages complémentaires"]]
    assert any("Mur en gabions" in n for n in noms) and len(noms) == 2
    c0 = chiffrer(calculer(Parametres(), R), A, R, O, F)
    assert c.prix_vente_ht > c0.prix_vente_ht


def test_transport_et_moins_cher_rendu():
    four = {"fournisseurs": [{"nom": "Carrière", "lat": 43.6, "lon": 5.3}, {"nom": "Carrière proche", "lat": 43.66, "lon": 5.26}],
            "offres": [{"code": "G_48", "fournisseur": "Carrière proche", "prix": 36, "date": "2026-10-01"}]}
    p = Parametres(lat=43.65, lon=5.25)
    c = chiffrer(calculer(p, R), A, R, O, four)
    tr = [l for l in c.lignes if l.code == "TRANSPORT"]
    assert tr and all(l.fournitures > 0 for l in tr)
    g48 = [l for l in c.lignes if l.code == "G_48"]
    assert g48[0].fournisseur == "Carrière proche"


def test_prix_lisse():
    a = {"prix_achat": 30, "historique": [{"date": "2026-09-01", "prix": 28}, {"date": "2026-10-01", "prix": 32}]}
    p, _ = transport.prix_lisse(a, {"hausse_annuelle": 0, "mois_lissage": 12})
    assert abs(p - 30) < 1e-6


def test_suivi_prevu_realise():
    r = calculer(Parametres(), R)
    c = chiffrer(r, A, R, O, F)
    real = {"heures": [{"lot": "Gabions", "heures": 40}, {"lot": "", "heures": 5}],
            "achats": [{"lot": "Granulats", "montant": 3000}]}
    s = suivi.suivre(c, real, 45)
    g = [x for x in s.lots if x.lot == "Gabions"][0]
    assert g.heures_reelles == 40 and s.explications
    lignes = [["Date", "Nom", "Chantier", "Heures", "Tâche"], ["2026-11-02", "Noé", "Dupont", "7,5", "Gabions"],
              ["2026-11-02", "Guillaume", "Autre", "8", "x"], ["2026-11-03", "Noé", "Dupont", "7h30", ""]]
    h, msg = suivi.importer_pointage(lignes, "dupont")
    assert len(h) == 2 and h[1]["heures"] == 7.5


def test_marches_et_everwin_et_memoire():
    r = calculer(Parametres(client="Commune", commune="Lambesc"), R)
    c = chiffrer(r, A, R, O, F)
    d = tempfile.mkdtemp()
    marches.exporter_marches(r, c, R, os.path.join(d, "m.xlsx"))
    n = marches.exporter_everwin(r, c, A, R, os.path.join(d, "e.csv"))
    assert n > 10
    t = marches.textes_memoire_regles(r, c, R)
    marches.exporter_memoire(r, c, R, t, os.path.join(d, "m.docx"), False)
    assert os.path.getsize(os.path.join(d, "m.docx")) > 5000


def test_dxf_aller_retour():
    plan = {"maison": {"x": 0, "y": 0, "w": 10, "h": 8}, "objets": {"FV": {"x": 20, "y": 0}, "FH": {"x": 28, "y": 0}, "EP": {"x": 0, "y": 12}},
            "arbres": [[5, 20]], "limites": [[[-2, -2], [40, -2], [40, 30]]]}
    r = calculer(Parametres(plan=plan), R)
    f = os.path.join(tempfile.mkdtemp(), "p.dxf")
    dxf.exporter_dxf(r, f)
    prims, emprise, k = dxf.lire_dxf(f)
    assert len(prims) > 20 and emprise[2] - emprise[0] > 35


def test_filiere_perso():
    d = dict(FILIERES["microstation"])
    d["nom"] = "Micro-station Test 6 EH"
    d["modeles"] = [6]
    d["dimensions"] = {"6": [3.0, 1.6]}
    REG.enregistrer_filieres_perso({"perso_test": d})
    recharger_filieres()
    assert "perso_test" in FILIERES
    r = calculer(Parametres(filiere="perso_test", eh=5), R)
    assert r.modele == 6
    REG.enregistrer_filieres_perso({})
    recharger_filieres()


def test_tournee():
    dep = (43.65, 5.26)
    pts = [("a", 43.70, 5.30), ("b", 43.60, 5.20), ("c", 43.71, 5.31), ("d", 43.59, 5.21)]
    o, km = optimiser_tournee(dep, pts)
    ordre = [p[0] for p in o]
    assert abs(ordre.index("a") - ordre.index("c")) == 1 and km > 0


def test_sauvegarde_aller_retour():
    p = Parc(REG.dossier_utilisateur() / "parc.sqlite")
    i = p.depuis_projet(Parametres(client="Sauvegarde").to_dict(), "2020-01-01")
    p.ajouter_analyse(i, {"date": "2026-05-01", "dbo5": 12, "mes": 20})
    p.fermer()
    f = os.path.join(tempfile.mkdtemp(), "s.json")
    sauvegarde.exporter(f)
    msg = sauvegarde.importer(f)
    assert "restaurée" in msg
    p = Parc(REG.dossier_utilisateur() / "parc.sqlite")
    assert any(x["client"] == "Sauvegarde" for x in p.installations()) and p.analyses()


def test_serveur_terrain():
    recus = []
    d = Path(tempfile.mkdtemp())
    s = terrain.ServeurTerrain(18765, d, lambda: [{"id": 1, "client": "Dupont", "commune": "Lambesc", "filiere_nom": "FV"}],
                               lambda iid, donnees, dos: recus.append((iid, donnees, dos)))
    s.demarrer()
    time.sleep(0.3)
    try:
        html = urllib.request.urlopen(f"http://127.0.0.1:18765/i/1?code={s.code}").read().decode()
        assert "Enregistrer le rapport" in html
        b = "----x"
        corps = (f"--{b}\r\nContent-Disposition: form-data; name=\"type\"\r\n\r\nEntretien\r\n"
                 f"--{b}\r\nContent-Disposition: form-data; name=\"controle\"\r\n\r\nPas d'odeur anormale\r\n"
                 f"--{b}\r\nContent-Disposition: form-data; name=\"photos\"; filename=\"a.jpg\"\r\nContent-Type: image/jpeg\r\n\r\n").encode() + \
            b"\xff\xd8\xff\xe0JPEG" + f"\r\n--{b}--\r\n".encode()
        req = urllib.request.Request(f"http://127.0.0.1:18765/i/1?code={s.code}", data=corps,
                                     headers={"Content-Type": f"multipart/form-data; boundary={b}"})
        rep = urllib.request.urlopen(req).read().decode()
        assert "Rapport enregistré" in rep
        assert recus and recus[0][1]["controles"] == ["Pas d'odeur anormale"] and recus[0][1]["photos"] == ["photo_1.jpg"]
        try:
            urllib.request.urlopen("http://127.0.0.1:18765/?code=0000x")
            assert False
        except urllib.error.HTTPError as e:
            assert e.code == 403
    finally:
        s.arreter()

import math
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("PHYTOQUANT_DATA", tempfile.mkdtemp())

from phytoquant.engine.calcul import Parametres, calculer, FILIERES, calepiner  # noqa: E402
from phytoquant.engine.chiffrage import chiffrer, comparer  # noqa: E402
from phytoquant.engine.reglages import charger_reglages, charger_prix  # noqa: E402
from phytoquant.engine.parc import Parc  # noqa: E402

R = charger_reglages()
A = charger_prix()


def test_toutes_filieres_calculent_et_se_chiffrent():
    for cle, F in FILIERES.items():
        eh = 150 if F["famille"] == "collectif" else 6
        for ex in ("infiltration", "milieu"):
            r = calculer(Parametres(filiere=cle, eh=eh, exutoire=ex, alti=True), R)
            c = chiffrer(r, A, R)
            assert r.unites and c.prix_vente_ht > 0 and not c.manquants, cle


def test_fosse_toutes_eaux_volume():
    r = calculer(Parametres(filiere="fte_epandage", eh=7), R)
    assert r.unites[0].volume == 5


def test_filtre_a_sable_surface_dtu():
    r = calculer(Parametres(filiere="fte_fsnd", eh=5), R)
    fs = [u for u in r.unites if u.code == "FS"][0]
    assert math.isclose(fs.surface, 25) and math.isclose(fs.w, 5)
    r = calculer(Parametres(filiere="fte_fsnd", eh=3), R)
    assert math.isclose([u for u in r.unites if u.code == "FS"][0].surface, 20)


def test_tertre_base():
    r = calculer(Parametres(filiere="fte_tertre", eh=5, perm_tertre="peu"), R)
    t = [u for u in r.unites if u.code == "TERTRE"][0]
    assert math.isclose(t.w * t.L, 90, rel_tol=1e-6)


def test_collectif_400eh():
    r = calculer(Parametres(filiere="collectif_fpr", eh=400), R)
    assert math.isclose(r.blocs[0].surface, 480) and r.blocs[0].lits == 3
    assert math.isclose(r.blocs[1].surface, 320) and r.blocs[1].lits == 2


def test_relevage_si_pas_de_pente():
    r = calculer(Parametres(alti=True, z_maison=100, z_u1=100.5, z_u2=100.5, z_ex=100.5), R)
    assert r.postes >= 1
    r = calculer(Parametres(alti=True, z_maison=101.5, z_u1=100, z_u2=99.0, z_ex=98.0, p_fv=0.3, p_fh=0.6), R)
    assert r.segments[0].gravitaire


def test_distances_depuis_plan():
    plan = {"maison": {"x": 0, "y": 0, "w": 10, "h": 8},
            "objets": {"FV": {"x": 20, "y": 0}, "FH": {"x": 28, "y": 0}, "EP": {"x": 0, "y": 10}},
            "arbres": [[5, 13]], "captages": [[60, 0]]}
    r = calculer(Parametres(dist_plan=True, plan=plan), R)
    assert math.isclose(r.longueurs["maison>FV"], 10.5)
    assert any(not c.ok for c in r.controles)          # épandage à 2 m de l'habitation
    assert any("Captage" in c.objet for c in r.controles)


def test_calepinage():
    m2, det = calepiner([("A", 4.0, 7.0)], [3.05, 4.57, 6.10], 0.15)
    assert math.isclose(m2, 4.57 * 7.0)
    m2, det = calepiner([("B", 20.0, 22.0)], [3.05, 15.25], 0.15)
    assert m2 > 20 * 22


def test_conditionnement_barres():
    r = calculer(Parametres(), R)
    c = chiffrer(r, A, R)
    pvc = [l for l in c.lignes if l.code == "PVC_100"]
    total = sum(l.q_commande for l in pvc)
    assert abs(total / 4 - round(total / 4)) < 1e-6


def test_comparatif_trie():
    lignes = comparer(Parametres(eh=5), A, R)
    assert len(lignes) >= 6
    ok = [l.prix_ht for l in lignes if not l.erreurs]
    assert ok == sorted(ok)


def test_parc_echeances():
    import datetime as dt
    p = Parc(Path(tempfile.mkdtemp()) / "p.db")
    i = p.depuis_projet(Parametres(client="X").to_dict(), "2020-01-15")
    p.enregistrer_contrat(i, True, 12, 200, "2020-01-15", "")
    p.ajouter_intervention(i, "2026-01-10", "Entretien")
    e = p.echeances(400, dt.date(2026, 6, 1))
    types = {x.type for x in e}
    assert "Entretien (contrat)" in types and "Faucardage" in types
    ent = [x for x in e if x.type == "Entretien (contrat)"][0]
    assert ent.date == dt.date(2027, 1, 10)

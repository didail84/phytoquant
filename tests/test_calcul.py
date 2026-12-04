import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from phytoquant.engine.calcul import Parametres, calculer  # noqa: E402


def test_aquatiris_5eh_surfaces():
    r = calculer(Parametres(filiere="aq_fvfh", eh=5))
    assert r.modele == 5
    assert math.isclose(r.fv.surface, 10.0)
    assert math.isclose(r.fh.surface, 10.0)
    assert r.fv.lits == 2
    assert math.isclose(r.fv.s_lit, 5.0)


def test_aquatiris_11eh_prend_modele_12():
    r = calculer(Parametres(filiere="aq_fvfh", eh=11))
    assert r.modele == 12
    noms = [l.designation for _, ls in r.sections for l in ls]
    assert "Dispositif de bâchée" in noms


def test_phytostation_7eh_prend_modele_8():
    r = calculer(Parametres(filiere="phyto", eh=7))
    assert r.modele == 8
    assert math.isclose(r.fv.surface, 13.8)
    assert math.isclose(r.fh.surface, 10.4)
    assert math.isclose(r.fv.h_filtre, 1.0)


def test_fv_seul_sans_fh():
    r = calculer(Parametres(filiere="aq_fv", eh=4))
    assert r.fh is None


def test_hors_gamme():
    r = calculer(Parametres(filiere="phyto", eh=20))
    assert r.modele == 18
    assert any(n == "erreur" for n, _ in r.alertes)


def test_epandage_dtu():
    r = calculer(Parametres(eh=5, perm="hi"))
    assert r.ep.l_tot == 45
    r = calculer(Parametres(eh=7, perm="lo_max", l_ligne=30))
    assert r.ep.l_tot == 150
    assert r.ep.n == 5
    assert r.ep.l <= 30


def test_epandage_sol_inadapte():
    r = calculer(Parametres(perm="bad"))
    assert r.ep.n == 0


def test_volumes_couches_fv():
    r = calculer(Parametres(filiere="aq_fvfh", eh=5))
    vols = {c.granulo_court: c.volume for c in r.fv.couches}
    assert math.isclose(vols["4/8"], 3.0)
    assert math.isclose(vols["10/20"], 2.0)


def test_pouzzolane_conserve_volume():
    r = calculer(Parametres(filiere="phyto", eh=5))
    total = sum(c.volume for c in r.fh.couches)
    assert math.isclose(total, r.fh.surface * 0.5, rel_tol=1e-9)


def test_gabions_positifs():
    r = calculer(Parametres())
    assert r.gabions_ml > 0 and r.gabions_modules > 0


def test_aller_retour_parametres():
    p = Parametres(client="Dupont", eh=8, w_fv=2.2)
    assert Parametres.from_dict(p.to_dict()) == p

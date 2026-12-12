"""Démarrage réel de la fenêtre (sans écran : QT_QPA_PLATFORM=offscreen) et menu « Envoyer vers Roseau Gestion »."""
import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("PHYTOQUANT_DATA", tempfile.mkdtemp())
os.environ.setdefault("DIDAIL_DOSSIER", tempfile.mkdtemp())
QtWidgets = pytest.importorskip("PySide6.QtWidgets")


def test_fenetre_et_export_lot(monkeypatch):
    from phytoquant.ui import main_window as MW
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    w = MW.FenetrePrincipale()
    noms = [a.text() for a in w.findChildren(MW.QAction)]
    assert any("Roseau Gestion" in n for n in noms)
    f = Path(tempfile.mkdtemp()) / "lot.json"
    monkeypatch.setattr(w, "_demander", lambda *a, **k: str(f))
    monkeypatch.setattr(MW.QMessageBox, "information", lambda *a, **k: None)
    monkeypatch.setattr(MW.QMessageBox, "warning", lambda *a, **k: (_ for _ in ()).throw(AssertionError(a[2] if len(a) > 2 else a)))
    w.exporter_lot()
    assert f.exists() and '"didail-lot"' in f.read_text(encoding="utf-8")
    w.close()
    app.processEvents()


def test_mention_de_propriete_en_bas_de_la_fenetre():
    from phytoquant.ui import main_window as MW
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    w = MW.FenetrePrincipale()
    lab = w.statusBar().findChild(QtWidgets.QLabel, "mention")
    assert lab is not None
    assert lab.text() == "© DIDIER BELTRAN — Toute reproduction et modification du logiciel est interdite."
    w.close()
    app.processEvents()


def test_menu_partager_envoyer_imprimer_numeriser_documents():
    from phytoquant.ui import main_window as MW
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    w = MW.FenetrePrincipale()
    menus = {a.text().replace("&", ""): a.menu() for a in w.menuBar().actions() if a.menu()}
    assert "Partager" in menus
    textes = " ".join(a.text() for a in menus["Partager"].actions())
    for mot in ("Envoyer", "Imprimer", "PDF", "Numériser", "Documents"):
        assert mot in textes
    w.close()
    app.processEvents()

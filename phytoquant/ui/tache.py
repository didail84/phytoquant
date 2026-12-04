"""Exécution des appels réseau en arrière-plan pour ne pas figer la fenêtre."""
from __future__ import annotations

from PySide6.QtCore import QThread, Signal, Qt
from PySide6.QtWidgets import QApplication


class Tache(QThread):
    fini = Signal(object, str)

    def __init__(self, fonction, *args, parent=None):
        super().__init__(parent)
        self.fonction, self.args = fonction, args

    def run(self):
        try:
            self.fini.emit(self.fonction(*self.args), "")
        except Exception as ex:  # message transmis à l'interface
            self.fini.emit(None, str(ex) or ex.__class__.__name__)


def lancer(parent, fonction, *args, rappel=None):
    """Lance fonction(*args) dans un fil séparé ; rappel(résultat, erreur) est appelé dans l'interface."""
    t = Tache(fonction, *args, parent=parent)
    if not hasattr(parent, "_taches"):
        parent._taches = set()
    parent._taches.add(t)
    if rappel:
        t.fini.connect(rappel, Qt.QueuedConnection)
    t.finished.connect(lambda: parent._taches.discard(t))
    QApplication.setOverrideCursor(Qt.BusyCursor)
    t.finished.connect(QApplication.restoreOverrideCursor)
    t.start()
    return t

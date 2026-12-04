"""Palette et feuille de style de PhytoQuant (thème clair ou sombre, choisi dans Réglages)."""

C_CLAIR = {
    "fond": "#EEF2EF",
    "surface": "#FFFFFF",
    "surface2": "#F6F8F6",
    "encre": "#18231F",
    "gris": "#5B6B64",
    "ligne": "#D3DCD7",
    "accent": "#2E6A57",
    "accent_clair": "#DCEBE4",
    "roseau": "#A9C8A0",
    "roseau2": "#CFE1C8",
    "eau": "#4F8FA8",
    "gabion": "#7A8580",
    "dtu": "#2D5B8A",
    "bouton_texte": "#FFFFFF",
}

C_SOMBRE = {
    "fond": "#121816",
    "surface": "#1B2421",
    "surface2": "#222D29",
    "encre": "#E3EBE7",
    "gris": "#9AAAA3",
    "ligne": "#33413C",
    "accent": "#6DBE9F",
    "accent_clair": "#2A3F37",
    "roseau": "#4E7A55",
    "roseau2": "#3B5E42",
    "eau": "#6FB0CC",
    "gabion": "#9AA5A0",
    "dtu": "#8DB6E3",
    "bouton_texte": "#0E1A15",
}


def _theme() -> str:
    try:
        from ..engine.reglages import charger_reglages
        return charger_reglages().get("theme", "clair")
    except Exception:
        return "clair"


THEME = _theme()
C = C_SOMBRE if THEME == "sombre" else C_CLAIR

ORIGINE_COULEURS = {
    # origine: (texte, fond)
    "agrement": ("#2E7D4F", "#E1F1E6"),
    "dtu": ("#2D5B8A", "#E0EAF5"),
    "calcul": ("#5B6B64", "#ECEFED"),
    "confirmer": ("#9A5B00", "#FBEBD2"),
    "info": ("#5B6B64", "#F2F4F3"),
}

ALERTE_COULEURS = {
    "info": ("#2D5B8A", "#E0EAF5"),
    "attention": ("#9A5B00", "#FBEBD2"),
    "erreur": ("#A33B2B", "#F8E1DC"),
}

QSS = f"""
QMainWindow, QWidget#racine {{ background: {C['fond']}; }}
QWidget {{ color: {C['encre']}; font-size: 13px; }}
QScrollArea#panneau {{ background: {C['surface']}; border: 1px solid {C['ligne']}; border-radius: 6px; }}
QWidget#panneauInterieur {{ background: {C['surface']}; }}
QGroupBox {{ border: none; border-top: 1px solid {C['ligne']}; margin-top: 18px; padding-top: 10px; font-weight: 600; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 0; top: 2px; color: {C['accent']};
    font-size: 13px; letter-spacing: 1px; }}
QLineEdit, QDoubleSpinBox, QSpinBox, QComboBox {{ background: {C['surface2']}; border: 1px solid {C['ligne']};
    border-radius: 4px; padding: 4px 6px; min-height: 20px; }}
QLineEdit:focus, QDoubleSpinBox:focus, QSpinBox:focus, QComboBox:focus {{ border: 1px solid {C['accent']}; }}
QFrame#tuile {{ background: {C['surface']}; border: 1px solid {C['ligne']}; border-radius: 6px; }}
QLabel#tuileK {{ color: {C['gris']}; font-size: 10px; letter-spacing: 1px; }}
QLabel#tuileV {{ font-size: 20px; font-weight: 700; }}
QLabel#tuileS {{ color: {C['gris']}; font-size: 11px; }}
QLabel#titre {{ font-size: 26px; font-weight: 800; }}
QLabel#sousTitre {{ color: {C['gris']}; }}
QTabWidget::pane {{ border: 1px solid {C['ligne']}; border-radius: 6px; background: {C['surface']}; top: -1px; }}
QTabBar::tab {{ background: transparent; padding: 8px 16px; border: none; color: {C['gris']}; font-weight: 600; }}
QTabBar::tab:selected {{ color: {C['accent']}; border-bottom: 2px solid {C['accent']}; }}
QTableWidget {{ background: {C['surface']}; border: none; gridline-color: {C['ligne']}; }}
QHeaderView::section {{ background: {C['surface2']}; border: none; border-bottom: 1px solid {C['ligne']};
    padding: 6px; color: {C['gris']}; font-weight: 600; font-size: 11px; }}
QPushButton {{ background: {C['accent']}; color: {C['bouton_texte']}; border: none; border-radius: 4px; padding: 6px 12px; font-weight: 600; }}
QPushButton:hover {{ background: {C['eau']}; }}
QPushButton#secondaire {{ background: transparent; color: {C['accent']}; border: 1px solid {C['accent']}; }}
QToolBar {{ background: {C['surface']}; border-bottom: 1px solid {C['ligne']}; spacing: 4px; padding: 4px; }}
QToolBar QToolButton {{ padding: 4px 10px; border-radius: 4px; }}
QToolBar QToolButton:hover {{ background: {C['accent_clair']}; }}
QToolBar QToolButton:checked {{ background: {C['accent_clair']}; color: {C['accent']}; font-weight: 600; }}
QListWidget {{ background: {C['surface']}; border: 1px solid {C['ligne']}; border-radius: 4px; }}
QTextBrowser {{ background: {C['surface']}; border: none; }}
QStatusBar {{ color: {C['gris']}; }}
QMenuBar, QMenu {{ background: {C['surface']}; color: {C['encre']}; }}
QMenu::item:selected {{ background: {C['accent_clair']}; }}
QPlainTextEdit, QTextEdit {{ background: {C['surface2']}; color: {C['encre']}; border: 1px solid {C['ligne']}; border-radius: 4px; }}
QTableWidget::item:selected {{ background: {C['accent_clair']}; color: {C['encre']}; }}
QCheckBox, QLabel {{ background: transparent; }}
QCheckBox::indicator {{ width: 14px; height: 14px; border: 1px solid {C['gris']}; border-radius: 3px; background: {C['surface2']}; }}
QCheckBox::indicator:checked {{ background: {C['accent']}; border-color: {C['accent']}; }}
"""

NAV_QSS = f"""
QListWidget#nav {{ background: #16201C; border: none; color: #DCE6E1; font-size: 13px; font-weight: 600; outline: 0; }}
QListWidget#nav::item {{ padding: 14px 12px; border-left: 3px solid transparent; }}
QListWidget#nav::item:selected {{ background: #24332D; color: white; border-left: 3px solid {C['roseau']}; }}
QListWidget#nav::item:hover {{ background: #22302B; }}
"""


def appliquer_palette(app) -> None:
    """Palette Qt cohérente avec le thème (cases à cocher, listes, champs)."""
    from PySide6.QtGui import QPalette, QColor
    pal = app.palette()
    for role, cle in [(QPalette.Window, "fond"), (QPalette.Base, "surface2"), (QPalette.AlternateBase, "surface"),
                      (QPalette.Text, "encre"), (QPalette.WindowText, "encre"), (QPalette.Button, "surface"),
                      (QPalette.ButtonText, "encre"), (QPalette.Highlight, "accent"), (QPalette.ToolTipBase, "surface"),
                      (QPalette.ToolTipText, "encre"), (QPalette.PlaceholderText, "gris")]:
        pal.setColor(role, QColor(C[cle]))
    pal.setColor(QPalette.HighlightedText, QColor(C["bouton_texte"]))
    app.setPalette(pal)

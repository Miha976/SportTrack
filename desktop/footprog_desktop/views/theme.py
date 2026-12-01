"""Thème sombre aligné sur l'appli React (mêmes couleurs de fond, de texte et de modules)."""
BG, BG2, SURFACE, SURFACE2, SURFACE3 = "#0b0f17", "#0f1520", "#141a24", "#1a2230", "#222c3d"
BORDER, BORDER_STRONG = "#253043", "#33415a"
TEXT, TEXT2, TEXT3 = "#e8edf5", "#9aa7bd", "#6b778c"
GOOD, WARN, SERIOUS, CRITICAL = "#0aac23", "#fbb315", "#f18a59", "#dc3c3d"

MODULES = {  # clé: (libellé, couleur, disponible)
    "overview": ("Vue d'ensemble", "#a3e635", True),
    "progress": ("Progression", "#22d3ee", True),
    "program": ("Programme", "#60a5fa", True),
    "goals": ("Objectifs", "#fbbf24", False),
    "watch": ("Montre & import", "#f472b6", False),
}
MODULE_COLOR = {"sessions": "#fb923c", "load": "#60a5fa", "sleep": "#a78bfa", "recovery": "#34d399", **{k: v[1] for k, v in MODULES.items()}}

CATEGORIES = {
    "footing": ("Footing", "#338ced"), "fractionne": ("Fractionné", "#e76624"), "renforcement": ("Renforcement", "#00a888"),
    "appuis": ("Appuis & vitesse", "#d28e05"), "technique_mur": ("Technique au mur", "#e24d8b"),
    "collectif": ("Entraînement club", "#0aac23"), "match": ("Match", "#9887ef"), "recuperation": ("Récupération", "#eb6263"),
}

QSS = f"""
* {{ font-family: "Inter", "Segoe UI", system-ui, sans-serif; font-size: 13px; color: {TEXT}; }}
QMainWindow, QDialog, #page {{ background: {BG}; }}
#sidebar {{ background: {BG2}; border-right: 1px solid {BORDER}; }}
#brand {{ font-size: 18px; font-weight: 700; padding: 18px 16px 12px 16px; }}
#account {{ color: {TEXT2}; padding: 0 16px 12px 16px; }}
QPushButton#nav {{ text-align: left; padding: 10px 14px; margin: 2px 8px; border: none; border-radius: 10px; background: transparent; color: {TEXT2}; }}
QPushButton#nav:hover {{ background: {SURFACE2}; color: {TEXT}; }}
QPushButton#nav:checked {{ background: {SURFACE3}; color: {TEXT}; font-weight: 600; }}
QPushButton#nav:disabled {{ color: {TEXT3}; }}
QPushButton {{ background: {SURFACE2}; border: 1px solid {BORDER_STRONG}; border-radius: 10px; padding: 8px 14px; }}
QPushButton:hover {{ background: {SURFACE3}; }}
QPushButton#primary {{ background: #a3e635; color: #0b0f17; border: none; font-weight: 600; }}
QPushButton#primary:disabled {{ background: {SURFACE3}; color: {TEXT3}; }}
QLineEdit, QSpinBox, QDoubleSpinBox, QDateEdit, QComboBox, QPlainTextEdit {{ background: {SURFACE}; border: 1px solid {BORDER_STRONG}; border-radius: 10px; padding: 7px 10px; selection-background-color: #33415a; }}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QDateEdit:focus, QComboBox:focus, QPlainTextEdit:focus {{ border-color: #a3e635; }}
QPushButton#seg {{ padding: 6px 12px; border-radius: 8px; background: {SURFACE}; color: {TEXT2}; }}
QPushButton#seg:checked {{ background: {SURFACE3}; color: {TEXT}; border-color: #22d3ee; }}
QToolTip {{ background: {SURFACE2}; color: {TEXT}; border: 1px solid {BORDER_STRONG}; padding: 6px; }}
#card {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 16px; }}
#h1 {{ font-size: 22px; font-weight: 700; }}
#h2 {{ font-size: 15px; font-weight: 600; }}
#muted {{ color: {TEXT2}; }}
#faint {{ color: {TEXT3}; font-size: 12px; }}
#value {{ font-size: 24px; font-weight: 700; }}
#error {{ color: {SERIOUS}; }}
QTableWidget {{ background: {SURFACE}; border: none; gridline-color: transparent; alternate-background-color: {BG2}; }}
QHeaderView::section {{ background: {SURFACE}; color: {TEXT3}; border: none; border-bottom: 1px solid {BORDER}; padding: 6px; font-weight: 600; }}
QTableWidget::item {{ padding: 6px; border-bottom: 1px solid {BORDER}; }}
QCheckBox {{ spacing: 6px; }}
QListWidget {{ background: {SURFACE}; border: 1px solid {BORDER_STRONG}; border-radius: 10px; }}
QComboBox QAbstractItemView {{ background: {SURFACE2}; selection-background-color: {SURFACE3}; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: {BORDER_STRONG}; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QStatusBar {{ background: {BG2}; color: {TEXT2}; border-top: 1px solid {BORDER}; }}
"""

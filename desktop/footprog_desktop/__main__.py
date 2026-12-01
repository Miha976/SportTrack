"""Lancement : python -m footprog_desktop [--backup fichier.json]"""
import argparse
import sys

from PySide6.QtCore import QLocale
from PySide6.QtWidgets import QApplication

from .viewmodels.session import SessionViewModel
from .views.main_window import MainWindow
from .views.theme import QSS


def main() -> int:
    p = argparse.ArgumentParser(prog="footprog_desktop")
    p.add_argument("--backup", help="ouvrir une sauvegarde JSON au lieu du compte")
    args = p.parse_args()
    QLocale.setDefault(QLocale(QLocale.Language.French, QLocale.Country.France))
    app = QApplication(sys.argv)
    app.setApplicationName("FootProg")
    app.setStyleSheet(QSS)
    session = SessionViewModel()
    win = MainWindow(session)
    win.show()
    if args.backup:
        session.open_backup(args.backup)
    else:
        session.restore()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

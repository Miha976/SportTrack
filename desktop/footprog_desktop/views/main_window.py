from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QButtonGroup, QHBoxLayout, QLabel, QMainWindow, QPushButton, QStackedWidget, QVBoxLayout,
                               QWidget)

from ..viewmodels.overview import OverviewViewModel
from ..viewmodels.progress import ProgressViewModel
from ..viewmodels.program import ProgramViewModel
from ..viewmodels.goals import GoalsViewModel
from ..viewmodels.imports import ImportViewModel
from ..viewmodels.coach import CoachViewModel
from ..viewmodels.session import SessionViewModel
from . import theme
from .login import LoginPage
from .overview import OverviewPage
from .progress import ProgressPage
from .program import ProgramPage
from .goals import GoalsPage
from .imports import ImportPage
from .coach import CoachPage


class Placeholder(QWidget):
    def __init__(self, title: str, text: str):
        super().__init__(objectName="page")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.addWidget(QLabel(title, objectName="h1"))
        lay.addWidget(QLabel(text, objectName="muted"))
        lay.addStretch(1)


class MainWindow(QMainWindow):
    def __init__(self, session: SessionViewModel):
        super().__init__()
        self.session = session
        self.overview_vm = OverviewViewModel()
        self.progress_vm = ProgressViewModel()
        self.program_vm = ProgramViewModel(session)
        self.goals_vm = GoalsViewModel(session)
        self.import_vm = ImportViewModel(session)
        self.coach_vm = CoachViewModel(session)
        self.setWindowTitle("FootProg")
        self.resize(1200, 800)

        self.root = QStackedWidget()
        self.setCentralWidget(self.root)
        self.login = LoginPage(session)
        self.root.addWidget(self.login)

        app = QWidget()
        h = QHBoxLayout(app)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        side = QWidget(objectName="sidebar")
        side.setFixedWidth(230)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 0, 0, 12)
        sl.setSpacing(0)
        sl.addWidget(QLabel("⚽ FootProg", objectName="brand"))
        self.account = QLabel(objectName="account")
        self.account.setWordWrap(True)
        sl.addWidget(self.account)

        self.pages = QStackedWidget()
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        for i, (key, (label, color, ready)) in enumerate(theme.MODULES.items()):
            b = QPushButton(f"●  {label.replace('&', '&&')}" + ("" if ready else "  · bientôt"), objectName="nav")
            b.setCheckable(True)
            b.setEnabled(ready)
            b.setStyleSheet(f"QPushButton#nav:checked {{ border-left: 3px solid {color}; }}")
            self.group.addButton(b, i)
            sl.addWidget(b)
            page = {"overview": lambda: OverviewPage(self.overview_vm), "progress": lambda: ProgressPage(self.progress_vm),
                     "program": lambda: ProgramPage(self.program_vm),
                     "goals": lambda: GoalsPage(self.goals_vm),
                     "watch": lambda: ImportPage(self.import_vm),
                     "coach": lambda: CoachPage(self.coach_vm)}.get(
                key, lambda: Placeholder(label, "À venir."))()
            self.pages.addWidget(page)
        self.group.idClicked.connect(self.pages.setCurrentIndex)
        self.group.button(0).setChecked(True)
        sl.addStretch(1)
        self.refresh = QPushButton("Actualiser")
        self.logout = QPushButton("Se déconnecter")
        for b in (self.refresh, self.logout):
            sl.addWidget(b)
            sl.setAlignment(b, Qt.AlignmentFlag.AlignHCenter)
            b.setFixedWidth(200)
        h.addWidget(side)
        h.addWidget(self.pages, 1)
        self.root.addWidget(app)
        self.app_page = app

        self.refresh.clicked.connect(session.reload)
        self.logout.clicked.connect(session.sign_out)
        session.data_changed.connect(self._on_data)
        session.signed_out.connect(self._on_signed_out)
        session.busy_changed.connect(lambda b: self.statusBar().showMessage("Chargement…" if b else "", 0))
        session.error.connect(lambda m: self.statusBar().showMessage(m, 8000) if self.root.currentWidget() is app else None)

    def _on_data(self, ds):
        self.overview_vm.set_dataset(ds)
        self.progress_vm.set_dataset(ds)
        self.program_vm.set_dataset(ds)
        self.goals_vm.set_dataset(ds)
        self.import_vm.set_dataset(ds)
        self.coach_vm.set_dataset(ds)
        online = self.session.email is not None
        self.account.setText(self.session.email if online else "Hors ligne (sauvegarde)")
        self.logout.setText("Se déconnecter" if online else "Fermer la sauvegarde")
        self.root.setCurrentWidget(self.app_page)

    def _on_signed_out(self):
        self.overview_vm.set_dataset(None)
        self.progress_vm.set_dataset(None)
        self.program_vm.set_dataset(None)
        self.goals_vm.set_dataset(None)
        self.import_vm.set_dataset(None)
        self.coach_vm.set_dataset(None)
        self.root.setCurrentWidget(self.login)

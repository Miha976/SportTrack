"""Connexion par code e-mail, en deux étapes (comme sur le téléphone)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QFileDialog, QSizePolicy, QHBoxLayout, QLabel, QLineEdit, QPushButton, QStackedWidget, QVBoxLayout, QWidget

from ..viewmodels.session import SessionViewModel


class LoginPage(QWidget):
    def __init__(self, vm: SessionViewModel):
        super().__init__()
        self.vm = vm
        self.setObjectName("page")
        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)

        card = QFrame(objectName="card")
        card.setFixedWidth(420)
        card.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Maximum)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(28, 28, 28, 28)
        lay.setSpacing(12)
        lay.addWidget(QLabel("FootProg — bureau", objectName="h1"))
        intro = QLabel("Connecte-toi avec le même compte que sur ton téléphone : tu reçois un code par e-mail.", objectName="muted")
        intro.setWordWrap(True)
        lay.addWidget(intro)

        self.steps = QStackedWidget()
        # étape 1 : e-mail
        s1 = QWidget()
        l1 = QVBoxLayout(s1)
        l1.setContentsMargins(0, 0, 0, 0)
        self.email = QLineEdit(placeholderText="ton@email.fr")
        self.send = QPushButton("Recevoir un code", objectName="primary")
        l1.addWidget(self.email)
        l1.addWidget(self.send)
        self.have_code = QPushButton("J'ai déjà un code")
        l1.addWidget(self.have_code)
        # étape 2 : code
        s2 = QWidget()
        l2 = QVBoxLayout(s2)
        l2.setContentsMargins(0, 0, 0, 0)
        self.sent_to = QLabel(objectName="muted")
        self.sent_to.setWordWrap(True)
        self.code = QLineEdit(placeholderText="Code reçu")
        self.code.setMaxLength(10)
        row = QHBoxLayout()
        self.back = QPushButton("Changer d'e-mail")
        self.verify = QPushButton("Se connecter", objectName="primary")
        row.addWidget(self.back)
        row.addWidget(self.verify, 1)
        l2.addWidget(self.sent_to)
        l2.addWidget(self.code)
        l2.addLayout(row)
        self.steps.addWidget(s1)
        self.steps.addWidget(s2)
        lay.addWidget(self.steps)

        self.err = QLabel(objectName="error")
        self.err.setWordWrap(True)
        self.err.hide()
        lay.addWidget(self.err)

        lay.addSpacing(8)
        offline = QPushButton("Ouvrir une sauvegarde JSON (hors ligne)")
        lay.addWidget(offline)
        outer.addWidget(card)

        self.send.clicked.connect(lambda: self._go(lambda: vm.send_code(self.email.text())))
        self.email.returnPressed.connect(self.send.click)
        self.verify.clicked.connect(lambda: self._go(lambda: vm.verify_code(self.email.text(), self.code.text())))
        self.code.returnPressed.connect(self.verify.click)
        self.have_code.clicked.connect(self._have_code)
        self.back.clicked.connect(lambda: self.steps.setCurrentIndex(0))
        offline.clicked.connect(self._open_backup)
        vm.code_sent.connect(self._on_sent)
        vm.error.connect(self._on_error)
        vm.busy_changed.connect(self._busy)

    def _go(self, fn):
        self.err.hide()
        fn()

    def _have_code(self):
        if "@" not in self.email.text():
            self._on_error("Saisis d'abord ton adresse e-mail")
            return
        self.err.hide()
        self.sent_to.setText(f"Saisis le dernier code reçu à {self.email.text().strip()}.")
        self.code.clear()
        self.steps.setCurrentIndex(1)
        self.code.setFocus()

    def _busy(self, b: bool):
        for w in (self.send, self.verify, self.back, self.have_code):
            w.setEnabled(not b)

    def _on_sent(self, email: str):
        self.sent_to.setText(f"Code envoyé à {email}. Vérifie aussi les spams.")
        self.code.clear()
        self.steps.setCurrentIndex(1)
        self.code.setFocus()

    def _on_error(self, msg: str):
        if self.isVisible():
            self.err.setText(msg)
            self.err.show()

    def _open_backup(self):
        path, _ = QFileDialog.getOpenFileName(self, "Sauvegarde FootProg", "", "JSON (*.json)")
        if path:
            self.vm.open_backup(path)

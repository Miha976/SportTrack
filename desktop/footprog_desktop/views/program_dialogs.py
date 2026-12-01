"""Fenêtres de dialogue du Programme : génération (avec aperçu avant création) et édition d'une séance type."""
from __future__ import annotations

from datetime import date, timedelta

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDateEdit, QDialog, QDialogButtonBox, QFormLayout,
                               QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QPlainTextEdit, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ..models.program import DAYS, DAYS_SHORT, INTENSITIES, LEVELS, GenerateRequest, Program, ProgramSession
from . import theme

FOCUSABLE = ["fractionne", "renforcement", "appuis", "technique_mur", "footing"]


def to_qdate(d: date) -> QDate:
    return QDate(d.year, d.month, d.day)


def from_qdate(q: QDate) -> date:
    return date(q.year(), q.month(), q.day())


def day_checks(selected: list[int]) -> tuple[QWidget, list[QCheckBox]]:
    w = QWidget()
    h = QHBoxLayout(w)
    h.setContentsMargins(0, 0, 0, 0)
    boxes = []
    for i, d in enumerate(DAYS_SHORT):
        b = QCheckBox(d)
        b.setChecked(i in selected)
        h.addWidget(b)
        boxes.append(b)
    h.addStretch(1)
    return w, boxes


def session_summary(s: ProgramSession) -> str:
    return f"{DAYS[s.day_of_week].capitalize()} · {s.title} · {s.duration_min} min · {INTENSITIES.get(s.intensity, s.intensity)}"


class GenerateDialog(QDialog):
    """Paramètres → aperçu de la semaine type et des remarques → création."""

    def __init__(self, parent=None, today: date | None = None):
        super().__init__(parent)
        self.setWindowTitle("Générer un programme")
        self.setMinimumWidth(640)
        today = today or date.today()
        lay = QVBoxLayout(self)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self.name = QLineEdit("Mon programme")
        self.start = QDateEdit(to_qdate(today + timedelta(days=(7 - today.weekday()) % 7 or 7)))
        self.start.setCalendarPopup(True)
        self.start.setDisplayFormat("dd/MM/yyyy")
        self.weeks = QSpinBox(minimum=1, maximum=24, value=6, suffix=" semaines")
        self.level = QComboBox()
        for k, v in LEVELS.items():
            self.level.addItem(v, k)
        self.level.setCurrentIndex(1)
        self.max_min = QSpinBox(minimum=15, maximum=120, value=60, singleStep=5, suffix=" min")
        avail_w, self.avail = day_checks([0, 2, 4])
        coll_w, self.coll = day_checks([1, 3])
        self.match = QComboBox()
        self.match.addItem("Pas de match", None)
        for i, d in enumerate(DAYS):
            self.match.addItem(d.capitalize(), i)
        self.match.setCurrentIndex(7)

        self.focus = QListWidget()
        self.focus.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.focus.setFixedHeight(130)
        for c in FOCUSABLE:
            it = QListWidgetItem(theme.CATEGORIES[c][0])
            it.setData(Qt.ItemDataRole.UserRole, c)
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(Qt.CheckState.Checked)
            self.focus.addItem(it)

        form.addRow("Nom", self.name)
        form.addRow("Début", self.start)
        form.addRow("Durée", self.weeks)
        form.addRow("Niveau", self.level)
        form.addRow("Séance max", self.max_min)
        form.addRow("Jours dispo (seul)", avail_w)
        form.addRow("Entraînements club", coll_w)
        form.addRow("Jour de match", self.match)
        form.addRow("Priorités", self.focus)
        hint = QLabel("Glisse pour ordonner : les premières priorités sont placées en premier.", objectName="faint")
        form.addRow("", hint)
        lay.addLayout(form)

        lay.addWidget(QLabel("Aperçu de la semaine type", objectName="h2"))
        self.preview = QLabel(objectName="muted")
        self.preview.setWordWrap(True)
        self.preview.setTextFormat(Qt.TextFormat.RichText)
        lay.addWidget(self.preview)

        self.buttons = QDialogButtonBox()
        self.create_btn = self.buttons.addButton("Créer et activer", QDialogButtonBox.ButtonRole.AcceptRole)
        self.create_btn.setObjectName("primary")
        self.buttons.addButton("Annuler", QDialogButtonBox.ButtonRole.RejectRole)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        lay.addWidget(self.buttons)

        for b in self.avail + self.coll:
            b.toggled.connect(self.refresh)
        for w in (self.weeks, self.max_min):
            w.valueChanged.connect(self.refresh)
        for w in (self.level, self.match):
            w.currentIndexChanged.connect(self.refresh)
        self.focus.itemChanged.connect(self.refresh)
        self.focus.model().rowsMoved.connect(self.refresh)
        self.program: Program | None = None
        self.refresh()

    def request(self) -> GenerateRequest:
        focus = [self.focus.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.focus.count())
                 if self.focus.item(i).checkState() == Qt.CheckState.Checked]
        return GenerateRequest(
            name=self.name.text().strip() or "Mon programme", start_date=from_qdate(self.start.date()), weeks=self.weeks.value(),
            available_days=[i for i, b in enumerate(self.avail) if b.isChecked()],
            collective_days=[i for i, b in enumerate(self.coll) if b.isChecked()],
            match_day=self.match.currentData(), focus=focus, level=self.level.currentData(), max_session_min=self.max_min.value())

    def refresh(self, *_):
        from ..models.program import generated_program
        req = self.request()
        self.program, notes = generated_program(req)
        lines = [session_summary(s) for s in self.program.sessions] or ["Aucune séance : coche au moins un jour disponible."]
        busy = [f"{DAYS[d].capitalize()} · entraînement club" for d in req.collective_days]
        if req.match_day is not None:
            busy.append(f"{DAYS[req.match_day].capitalize()} · match")
        html = "<br>".join(lines)
        if busy:
            html += f"<br><span style='color:{theme.TEXT3}'>" + " · ".join(busy) + "</span>"
        for k, (label, _c) in theme.CATEGORIES.items():  # noms lisibles à la place des clés
            notes = [n.replace(f"« {k} »", f"« {label} »") for n in notes]
        if notes:
            html += "<br><br>" + "<br>".join(f"• {n}" for n in notes)
        self.preview.setText(html)
        self.create_btn.setEnabled(bool(self.program.sessions))

    def result_program(self) -> Program:
        p = self.program
        p.name = self.name.text().strip() or "Mon programme"
        p.start_date = from_qdate(self.start.date())
        return p


EX_COLS = [("name", "Exercice"), ("sets", "Séries"), ("reps", "Répét."), ("duration_s", "Durée (s)"), ("note", "Note")]


class SessionDialog(QDialog):
    REMOVE = 2

    def __init__(self, s: ProgramSession, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Séance type" if s.id else "Nouvelle séance type")
        self.setMinimumWidth(620)
        self.original = s
        lay = QVBoxLayout(self)
        grid = QGridLayout()
        self.day = QComboBox()
        for i, d in enumerate(DAYS):
            self.day.addItem(d.capitalize(), i)
        self.day.setCurrentIndex(s.day_of_week)
        self.cat = QComboBox()
        for k, (label, _c) in theme.CATEGORIES.items():
            self.cat.addItem(label, k)
        self.cat.setCurrentIndex(list(theme.CATEGORIES).index(s.category))
        self.title = QLineEdit(s.title)
        self.duration = QSpinBox(minimum=5, maximum=240, singleStep=5, value=s.duration_min, suffix=" min")
        self.intensity = QComboBox()
        for k, v in INTENSITIES.items():
            self.intensity.addItem(v, k)
        self.intensity.setCurrentIndex(list(INTENSITIES).index(s.intensity) if s.intensity in INTENSITIES else 1)
        self.content = QPlainTextEdit(s.content)
        self.content.setFixedHeight(80)
        for r, (label, w) in enumerate([("Jour", self.day), ("Type", self.cat), ("Titre", self.title), ("Durée", self.duration),
                                        ("Intensité", self.intensity)]):
            grid.addWidget(QLabel(label, objectName="muted"), r, 0)
            grid.addWidget(w, r, 1)
        grid.addWidget(QLabel("Consignes", objectName="muted"), 5, 0, Qt.AlignmentFlag.AlignTop)
        grid.addWidget(self.content, 5, 1)
        lay.addLayout(grid)

        lay.addWidget(QLabel("Exercices", objectName="h2"))
        self.table = QTableWidget(0, len(EX_COLS))
        self.table.setHorizontalHeaderLabels([c[1] for c in EX_COLS])
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.setMinimumHeight(180)
        for ex in s.exercises:
            self._add_row(ex)
        lay.addWidget(self.table)
        row = QHBoxLayout()
        add = QPushButton("Ajouter un exercice")
        rem = QPushButton("Retirer la ligne")
        row.addWidget(add)
        row.addWidget(rem)
        row.addStretch(1)
        lay.addLayout(row)
        add.clicked.connect(lambda: self._add_row({}))
        rem.clicked.connect(lambda: self.table.removeRow(self.table.currentRow()) if self.table.currentRow() >= 0 else None)

        self.err = QLabel(objectName="error")
        self.err.hide()
        lay.addWidget(self.err)
        bottom = QHBoxLayout()
        if s.id is not None:
            self.remove_btn = QPushButton("Supprimer la séance")
            self.remove_btn.clicked.connect(lambda: self.done(self.REMOVE))
            bottom.addWidget(self.remove_btn)
        bottom.addStretch(1)
        bb = QDialogButtonBox()
        self.ok_btn = bb.addButton("Enregistrer", QDialogButtonBox.ButtonRole.AcceptRole)
        self.ok_btn.setObjectName("primary")
        bb.addButton("Annuler", QDialogButtonBox.ButtonRole.RejectRole)
        bb.accepted.connect(self._accept)
        bb.rejected.connect(self.reject)
        bottom.addWidget(bb)
        lay.addLayout(bottom)

    def _add_row(self, ex: dict):
        r = self.table.rowCount()
        self.table.insertRow(r)
        for c, (key, _l) in enumerate(EX_COLS):
            v = ex.get(key)
            self.table.setItem(r, c, QTableWidgetItem("" if v is None else str(v)))

    def exercises(self) -> list[dict]:
        out = []
        for r in range(self.table.rowCount()):
            vals = {k: (self.table.item(r, c).text().strip() if self.table.item(r, c) else "") for c, (k, _l) in enumerate(EX_COLS)}
            if not vals["name"]:
                continue
            ex: dict = {"name": vals["name"]}
            for k in ("sets", "reps", "duration_s"):
                if vals[k]:
                    if not vals[k].isdigit():
                        raise ValueError(f"« {vals['name']} » : {dict(EX_COLS)[k].lower()} doit être un nombre entier")
                    ex[k] = int(vals[k])
            if vals["note"]:
                ex["note"] = vals["note"]
            out.append(ex)
        return out

    def _accept(self):
        if not self.title.text().strip():
            self.err.setText("Le titre est obligatoire")
            self.err.show()
            return
        try:
            self.exercises()
        except ValueError as e:
            self.err.setText(str(e))
            self.err.show()
            return
        self.accept()

    def result_session(self) -> ProgramSession:
        return ProgramSession(self.day.currentData(), self.cat.currentData(), self.title.text().strip(), self.duration.value(),
                              self.intensity.currentData(), self.content.toPlainText().strip(), self.exercises(), self.original.id)

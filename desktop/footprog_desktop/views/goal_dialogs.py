from __future__ import annotations

from datetime import date, timedelta

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDateEdit, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QHBoxLayout,
                               QLabel, QLineEdit, QVBoxLayout, QWidget)

from ..models.goal import METRICS, PRESETS, Goal, Measurement
from . import theme
from .program_dialogs import from_qdate, to_qdate


def _num_box(maximum: float = 100000, decimals: int = 2) -> QDoubleSpinBox:
    b = QDoubleSpinBox(minimum=0, maximum=maximum, decimals=decimals)
    b.setSingleStep(1)
    return b


class GoalDialog(QDialog):
    def __init__(self, g: Goal | None = None, parent=None):
        super().__init__(parent)
        self.original = g
        self.setWindowTitle("Modifier l'objectif" if g else "Nouvel objectif")
        self.setMinimumWidth(520)
        lay = QVBoxLayout(self)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self.preset = QComboBox()
        self.preset.addItem("Partir de zéro", None)
        for name in PRESETS:
            self.preset.addItem(name, name)
        self.title = QLineEdit()
        self.metric = QComboBox()
        for k, (label, _u) in METRICS.items():
            self.metric.addItem(label, k)
        self.category = QComboBox()
        self.category.addItem("Toutes les séances", None)
        for k, (label, _c) in theme.CATEGORIES.items():
            self.category.addItem(label, k)
        self.period = QComboBox()
        self.period.addItem("Chaque semaine", "week")
        self.period.addItem("Cumul depuis le début", "total")
        self.direction = QComboBox()
        self.direction.addItem("↑ Augmenter", "increase")
        self.direction.addItem("↓ Diminuer (chrono, poids…)", "decrease")
        self.target = _num_box()
        self.has_base = QCheckBox("Valeur de départ")
        self.baseline = _num_box()
        base_w = QWidget()
        bh = QHBoxLayout(base_w)
        bh.setContentsMargins(0, 0, 0, 0)
        bh.addWidget(self.has_base)
        bh.addWidget(self.baseline, 1)
        self.unit = QLineEdit(placeholderText="km/h, s, km…")
        self.start = QDateEdit(to_qdate(date.today()), calendarPopup=True)
        self.start.setDisplayFormat("dd/MM/yyyy")
        self.has_deadline = QCheckBox("Échéance")
        self.deadline = QDateEdit(to_qdate(date.today() + timedelta(weeks=8)), calendarPopup=True)
        self.deadline.setDisplayFormat("dd/MM/yyyy")
        dl_w = QWidget()
        dh = QHBoxLayout(dl_w)
        dh.setContentsMargins(0, 0, 0, 0)
        dh.addWidget(self.has_deadline)
        dh.addWidget(self.deadline, 1)

        if g is None:
            form.addRow("Modèle", self.preset)
        for label, w in [("Titre", self.title), ("Mesure", self.metric), ("Type de séance", self.category), ("Période", self.period),
                         ("Sens", self.direction), ("Cible", self.target), ("", base_w), ("Unité", self.unit),
                         ("Début", self.start), ("", dl_w)]:
            form.addRow(label, w)
        self._labels = {w: form.labelForField(w) for w in (self.category, self.period, self.direction)}
        lay.addLayout(form)
        self.help = QLabel(objectName="faint")
        self.help.setWordWrap(True)
        lay.addWidget(self.help)
        self.err = QLabel(objectName="error")
        self.err.hide()
        lay.addWidget(self.err)
        bb = QDialogButtonBox()
        ok = bb.addButton("Enregistrer" if g else "Créer", QDialogButtonBox.ButtonRole.AcceptRole)
        ok.setObjectName("primary")
        bb.addButton("Annuler", QDialogButtonBox.ButtonRole.RejectRole)
        bb.accepted.connect(self._accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

        self.preset.currentIndexChanged.connect(self._apply_preset)
        self.metric.currentIndexChanged.connect(self._on_metric)
        self.has_base.toggled.connect(self.baseline.setEnabled)
        self.has_deadline.toggled.connect(self.deadline.setEnabled)
        if g:
            self._load(g)
        else:
            self.has_base.setChecked(False)
            self.has_deadline.setChecked(True)
            self._on_metric()
        self.baseline.setEnabled(self.has_base.isChecked())
        self.deadline.setEnabled(self.has_deadline.isChecked())

    def _set(self, combo: QComboBox, value) -> None:
        i = combo.findData(value)
        combo.setCurrentIndex(max(i, 0))

    def _load(self, g: Goal):
        self.title.setText(g.title)
        self._set(self.metric, g.metric)
        self._set(self.category, g.category)
        self._set(self.period, g.period)
        self._set(self.direction, g.direction)
        self.target.setValue(g.target_value)
        self.has_base.setChecked(g.baseline_value is not None)
        self.baseline.setValue(g.baseline_value or 0)
        self.unit.setText(g.unit)
        self.start.setDate(to_qdate(g.start_date))
        self.has_deadline.setChecked(g.deadline is not None)
        if g.deadline:
            self.deadline.setDate(to_qdate(g.deadline))
        self._on_metric(keep_unit=True)

    def _apply_preset(self):
        name = self.preset.currentData()
        if not name:
            return
        p = PRESETS[name]
        self.title.setText(name)
        self._set(self.metric, p["metric"])
        self._set(self.period, p.get("period", "week"))
        self._set(self.direction, p.get("direction", "increase"))
        self.target.setValue(p["target_value"])
        self.unit.setText(p["unit"])

    def _on_metric(self, *_, keep_unit: bool = False):
        m = self.metric.currentData()
        auto = m != "manual"
        for w in (self.category, self.period):
            w.setVisible(m in ("sessions_count", "duration_min", "distance_km") or (w is self.period and m == "sleep_avg_h"))
            self._labels[w].setVisible(w.isVisible())
        self.direction.setVisible(m == "manual")
        self._labels[self.direction].setVisible(m == "manual")
        if not keep_unit and auto:
            self.unit.setText(METRICS[m][1])
        self.unit.setReadOnly(auto)
        self.help.setText({
            "sessions_count": "Calculé tout seul à partir de tes séances enregistrées.",
            "duration_min": "Somme des durées de tes séances, calculée toute seule.",
            "distance_km": "Somme des distances (séances importées de la montre ou saisies).",
            "sleep_avg_h": "Moyenne de tes nuits (siestes exclues) : sur 7 jours glissants en mode « chaque semaine ».",
            "manual": "Tu ajoutes une mesure à chaque test (VMA, chrono, record…). Pour un chrono, choisis « Diminuer ».",
        }[m])

    def _accept(self):
        if not self.title.text().strip():
            self.err.setText("Le titre est obligatoire")
        elif self.target.value() <= 0:
            self.err.setText("La cible doit être supérieure à 0")
        elif self.has_deadline.isChecked() and from_qdate(self.deadline.date()) < from_qdate(self.start.date()):
            self.err.setText("L'échéance est avant la date de début")
        else:
            self.accept()
            return
        self.err.show()

    def result_goal(self) -> Goal:
        o = self.original
        m = self.metric.currentData()
        return Goal(
            title=self.title.text().strip(), metric=m, target_value=self.target.value(),
            category=self.category.currentData() if m in ("sessions_count", "duration_min", "distance_km") else None,
            period=self.period.currentData() if m != "manual" else "total",
            direction=self.direction.currentData() if m == "manual" else "increase",
            baseline_value=self.baseline.value() if self.has_base.isChecked() else None, unit=self.unit.text().strip(),
            start_date=from_qdate(self.start.date()),
            deadline=from_qdate(self.deadline.date()) if self.has_deadline.isChecked() else None,
            status=o.status if o else "active", id=o.id if o else None)


class MeasurementDialog(QDialog):
    def __init__(self, g: Goal, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Mesure · {g.title}")
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.date = QDateEdit(to_qdate(date.today()), calendarPopup=True)
        self.date.setDisplayFormat("dd/MM/yyyy")
        self.value = _num_box()
        if g.measurements:
            self.value.setValue(g.measurements[-1].value)
        self.value.setSuffix(f" {g.unit}" if g.unit else "")
        self.note = QLineEdit(placeholderText="Conditions du test, ressenti…")
        form.addRow("Date", self.date)
        form.addRow("Valeur", self.value)
        form.addRow("Note", self.note)
        lay.addLayout(form)
        bb = QDialogButtonBox()
        ok = bb.addButton("Ajouter", QDialogButtonBox.ButtonRole.AcceptRole)
        ok.setObjectName("primary")
        bb.addButton("Annuler", QDialogButtonBox.ButtonRole.RejectRole)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def result_measurement(self) -> Measurement:
        return Measurement(from_qdate(self.date.date()), self.value.value(), self.note.text().strip())

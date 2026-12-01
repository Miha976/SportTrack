from __future__ import annotations

import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QButtonGroup, QFrame, QGridLayout, QHBoxLayout, QLabel, QMessageBox, QProgressBar, QPushButton,
                               QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

from ..models.goal import METRICS, STATUSES, Goal
from ..viewmodels.goals import FILTERS, GoalsViewModel
from . import theme
from .charts import hover, make_plot
from .goal_dialogs import GoalDialog, MeasurementDialog

ACCENT = theme.MODULE_COLOR["goals"]


def _num(v) -> str:
    if v is None:
        return "—"
    return f"{v:.2f}".rstrip("0").rstrip(".").replace(".", ",")


class GoalCard(QFrame):
    def __init__(self, g: Goal, page: "GoalsPage"):
        super().__init__(objectName="card")
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        edit = page.vm.can_write
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(8)

        head = QHBoxLayout()
        t = QLabel(g.title, objectName="h2")
        t.setWordWrap(True)
        head.addWidget(t, 1)
        color = {"active": ACCENT, "done": theme.GOOD, "archived": theme.TEXT3}[g.status]
        chip = QLabel(STATUSES[g.status])
        chip.setStyleSheet(f"color:{theme.TEXT}; border:1px solid {color}; border-radius:8px; padding:2px 8px;")
        head.addWidget(chip, 0, Qt.AlignmentFlag.AlignTop)
        lay.addLayout(head)

        sub = [METRICS[g.metric][0].replace(" (auto)", "")]
        if g.category:
            sub.append(theme.CATEGORIES[g.category][0].lower())
        if g.metric != "manual":
            sub.append("sur 7 jours" if g.metric == "sleep_avg_h" and g.period == "week" else
                       "cette semaine" if g.period == "week" else f"depuis le {g.start_date.strftime('%d/%m/%Y')}")
        if g.direction == "decrease":
            sub.append("plus bas = mieux")
        if g.deadline:
            sub.append(("échéance dépassée : " if g.overdue else "échéance ") + g.deadline.strftime("%d/%m/%Y"))
        s = QLabel(" · ".join(sub), objectName="faint")
        s.setWordWrap(True)
        lay.addWidget(s)

        val = QLabel(f"<span style='font-size:22px;font-weight:700'>{_num(g.current)}</span>"
                     f"<span style='color:{theme.TEXT2}'> / {_num(g.target_value)} {g.unit}"
                     + (f" · départ {_num(g.baseline_value)}" if g.baseline_value is not None else "") + "</span>")
        lay.addWidget(val)
        bar_row = QHBoxLayout()
        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setValue(int(g.progress))
        bar.setTextVisible(False)
        bar.setFixedHeight(8)
        bar.setStyleSheet(f"QProgressBar{{background:{theme.SURFACE3};border:none;border-radius:4px;}}"
                          f"QProgressBar::chunk{{background:{theme.GOOD if g.progress >= 100 else ACCENT};border-radius:4px;}}")
        bar_row.addWidget(bar, 1)
        bar_row.addWidget(QLabel(f"{int(g.progress)} %", objectName="muted"))
        lay.addLayout(bar_row)

        if g.metric == "manual" and len(g.measurements) >= 2:
            plot = make_plot(140)
            xs = list(range(len(g.measurements)))
            ys = [m.value for m in g.measurements]
            plot.plot(xs, ys, pen=pg.mkPen(ACCENT, width=2), symbol="o", symbolSize=8, symbolBrush=ACCENT,
                      symbolPen=pg.mkPen(theme.SURFACE, width=2))
            plot.addItem(pg.InfiniteLine(pos=g.target_value, angle=0, pen=pg.mkPen(theme.TEXT2, style=Qt.PenStyle.DashLine)))
            if g.direction == "decrease":
                plot.getPlotItem().invertY(True)  # le haut = mieux, comme sur le mobile
            plot.getAxis("bottom").setTicks([[(i, m.date.strftime("%d/%m")) for i, m in enumerate(g.measurements)], []])
            plot.setXRange(-0.4, len(xs) - 0.6, padding=0)
            hover(plot, len(xs), lambda i: f"<b>{g.measurements[i].date.strftime('%d/%m/%Y')}</b> · "
                                           f"{_num(g.measurements[i].value)} {g.unit}"
                                           + (f"<br>{g.measurements[i].note}" if g.measurements[i].note else ""))
            lay.addWidget(plot)
        if g.metric == "manual" and g.measurements:
            for m in reversed(g.measurements[-4:]):
                r = QHBoxLayout()
                r.addWidget(QLabel(f"{m.date.strftime('%d/%m/%Y')} · {_num(m.value)} {g.unit}"
                                   + (f" · {m.note}" if m.note else ""), objectName="muted"), 1)
                if edit:
                    x = QPushButton("Retirer")
                    x.setStyleSheet("padding:2px 8px;")
                    x.clicked.connect(lambda _=False, m=m: page.vm.delete_measurement(m))
                    r.addWidget(x)
                lay.addLayout(r)

        if edit:
            actions = QHBoxLayout()
            if g.metric == "manual" and g.status == "active":
                add = QPushButton("Ajouter une mesure", objectName="primary")
                add.clicked.connect(lambda: page.add_measurement(g))
                actions.addWidget(add)
            mod = QPushButton("Modifier")
            mod.clicked.connect(lambda: page.edit(g))
            actions.addWidget(mod)
            if g.status == "active":
                done = QPushButton("Marquer atteint")
                done.clicked.connect(lambda: page.vm.set_status(g, "done"))
                actions.addWidget(done)
                arch = QPushButton("Archiver")
                arch.clicked.connect(lambda: page.vm.set_status(g, "archived"))
                actions.addWidget(arch)
            else:
                re = QPushButton("Réactiver")
                re.clicked.connect(lambda: page.vm.set_status(g, "active"))
                actions.addWidget(re)
            actions.addStretch(1)
            rm = QPushButton("Supprimer")
            rm.clicked.connect(lambda: page.delete(g))
            actions.addWidget(rm)
            lay.addLayout(actions)


class GoalsPage(QScrollArea):
    def __init__(self, vm: GoalsViewModel):
        super().__init__()
        self.vm = vm
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget(objectName="page")
        self.setWidget(body)
        self.lay = QVBoxLayout(body)
        self.lay.setContentsMargins(28, 24, 28, 24)
        self.lay.setSpacing(16)
        head = QHBoxLayout()
        head.addWidget(QLabel("Objectifs", objectName="h1"), 1)
        self.filters = QButtonGroup(self)
        for i, (label, _k) in enumerate(FILTERS):
            b = QPushButton(label, objectName="seg")
            b.setCheckable(True)
            b.setChecked(i == vm.filter)
            self.filters.addButton(b, i)
            head.addWidget(b)
        self.filters.idClicked.connect(vm.set_filter)
        head.addSpacing(12)
        self.new_btn = QPushButton("Nouvel objectif", objectName="primary")
        self.new_btn.clicked.connect(lambda: self.edit(None))
        head.addWidget(self.new_btn)
        self.lay.addLayout(head)
        self.readonly = QLabel("Hors ligne : lecture seule. Connecte-toi pour créer ou modifier des objectifs.", objectName="muted")
        self.lay.addWidget(self.readonly)
        self.host: QWidget | None = None
        self.lay.addStretch(1)
        vm.changed.connect(self.render)

    def render(self):
        self.readonly.setVisible(not self.vm.can_write)
        self.new_btn.setEnabled(self.vm.can_write)
        for i, n in enumerate(self.vm.counts()):
            self.filters.button(i).setText(f"{FILTERS[i][0]} ({n})")
        self.filters.button(self.vm.filter).setChecked(True)
        if self.host is not None:
            self.host.hide()
            self.host.deleteLater()
        self.host = QWidget()
        grid = QGridLayout(self.host)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(16)
        goals = self.vm.visible
        if not goals:
            grid.addWidget(QLabel("Aucun objectif ici." + (" Crée-en un avec « Nouvel objectif »." if self.vm.filter == 0 else ""),
                                  objectName="muted"), 0, 0)
        for i, g in enumerate(goals):
            grid.addWidget(GoalCard(g, self), i // 2, i % 2, Qt.AlignmentFlag.AlignTop)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        self.lay.insertWidget(self.lay.count() - 1, self.host)

    def edit(self, g: Goal | None):
        dlg = GoalDialog(g, self)
        if dlg.exec():
            self.vm.save(dlg.result_goal())

    def add_measurement(self, g: Goal):
        dlg = MeasurementDialog(g, self)
        if dlg.exec():
            self.vm.add_measurement(g, dlg.result_measurement())

    def delete(self, g: Goal):
        r = QMessageBox.question(self, "Supprimer l'objectif", f"Supprimer « {g.title} » et ses {len(g.measurements)} mesures ?")
        if r == QMessageBox.StandardButton.Yes:
            self.vm.delete(g)

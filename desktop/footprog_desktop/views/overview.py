from __future__ import annotations

import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (QFrame, QAbstractItemView, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QScrollArea, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from ..viewmodels.overview import OverviewViewModel
from . import theme


def _card() -> tuple[QWidget, QVBoxLayout]:
    w = QFrame(objectName="card")
    lay = QVBoxLayout(w)
    lay.setContentsMargins(16, 14, 16, 14)
    return w, lay


def _dot(color: str) -> QIcon:
    pm = QPixmap(10, 10)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QColor(color))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(1, 1, 8, 8)
    p.end()
    return QIcon(pm)


class Tile(QFrame):
    def __init__(self, module: str, title: str, value: str, detail: str):
        super().__init__(objectName="card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(4)
        head = QHBoxLayout()
        dot = QLabel()
        dot.setFixedSize(8, 8)
        dot.setStyleSheet(f"background:{theme.MODULE_COLOR.get(module, theme.TEXT2)};border-radius:4px;")
        head.addWidget(dot)
        head.addWidget(QLabel(title, objectName="muted"), 1)
        lay.addLayout(head)
        lay.addWidget(QLabel(value, objectName="value"))
        d = QLabel(detail, objectName="faint")
        d.setWordWrap(True)
        lay.addWidget(d)


class OverviewPage(QScrollArea):
    def __init__(self, vm: OverviewViewModel):
        super().__init__()
        self.vm = vm
        self.setWidgetResizable(True)
        body = QWidget(objectName="page")
        self.setWidget(body)
        self.lay = QVBoxLayout(body)
        self.lay.setContentsMargins(28, 24, 28, 24)
        self.lay.setSpacing(16)

        self.title = QLabel("Vue d'ensemble", objectName="h1")
        self.subtitle = QLabel(objectName="muted")
        self.lay.addWidget(self.title)
        self.lay.addWidget(self.subtitle)

        self.tiles = QGridLayout()
        self.tiles.setSpacing(12)
        self.lay.addLayout(self.tiles)

        chart_card, cl = _card()
        cl.addWidget(QLabel("Charge hebdomadaire (sRPE)", objectName="h2"))
        pg.setConfigOptions(antialias=True)
        self.plot = pg.PlotWidget(background=theme.SURFACE)
        self.plot.setFixedHeight(240)
        self.plot.setMenuEnabled(False)
        self.plot.setMouseEnabled(False, False)
        self.plot.hideButtons()
        for ax in ("left", "bottom"):
            a = self.plot.getAxis(ax)
            a.setPen(pg.mkPen(theme.BORDER_STRONG))
            a.setTextPen(pg.mkPen(theme.TEXT3))
        self.plot.showGrid(y=True, alpha=0.15)
        self.empty_chart = QLabel("Pas encore de séances.", objectName="faint")
        cl.addWidget(self.plot)
        cl.addWidget(self.empty_chart)
        self.lay.addWidget(chart_card)

        table_card, tl = _card()
        tl.addWidget(QLabel("Dernières séances", objectName="h2"))
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Date", "Type", "Séance", "Durée", "RPE"])
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.table.setShowGrid(False)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.setMinimumHeight(300)
        tl.addWidget(self.table)
        self.lay.addWidget(table_card)
        self.lay.addStretch(1)

        vm.changed.connect(self.render)

    def render(self):
        while self.tiles.count():
            w = self.tiles.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        ds = self.vm.dataset
        if ds is None:
            return
        c = ds.counts()
        self.subtitle.setText(f"Source : {ds.source} · {c['séances']} séances, {c['nuits']} nuits, {c['siestes']} siestes, "
                              f"{c['objectifs']} objectifs")
        for i, t in enumerate(self.vm.tiles()):
            self.tiles.addWidget(Tile(*t), i // 3, i % 3)

        weekly = self.vm.data.weekly_load.tail(12)
        self.plot.clear()
        has = len(weekly) > 0
        self.plot.setVisible(has)
        self.empty_chart.setVisible(not has)
        if has:
            xs = list(range(len(weekly)))
            bars = pg.BarGraphItem(x=xs, height=weekly["load"].tolist(), width=0.6,
                                   brush=pg.mkBrush(theme.MODULE_COLOR["load"]), pen=pg.mkPen(None))
            self.plot.addItem(bars)
            self.plot.setXRange(-0.6, max(len(xs), 8) - 0.4, padding=0)
            self.plot.getAxis("bottom").setTicks([[(x, w.strftime("%d/%m")) for x, w in zip(xs, weekly["week"])]])

        rows = self.vm.recent_workouts()
        self.table.setRowCount(len(rows))
        for r, w in enumerate(rows):
            label, color = theme.CATEGORIES.get(w["category"], (w["category"], theme.TEXT2))
            cat = QTableWidgetItem(_dot(color), label)  # la couleur sur la pastille, le texte reste neutre
            vals = [w["date"].strftime("%d/%m/%Y") if w["date"] else "", None, w["title"] or "",
                    f"{int(w['duration_min'] or 0)} min", "" if w["rpe"] is None or w["rpe"] != w["rpe"] else str(int(w["rpe"]))]
            for col, v in enumerate(vals):
                item = cat if col == 1 else QTableWidgetItem(v)
                if col in (3, 4):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.table.setItem(r, col, item)
        self.table.resizeColumnsToContents()
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)

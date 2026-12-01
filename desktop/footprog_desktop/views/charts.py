"""Briques de graphiques pyqtgraph : fond et axes du thème, axe des dates, info-bulle au survol."""
from __future__ import annotations

from typing import Callable

import pyqtgraph as pg
from PySide6.QtCore import QPointF
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QToolTip

from . import theme

pg.setConfigOptions(antialias=True)


def make_plot(height: int = 240) -> pg.PlotWidget:
    p = pg.PlotWidget(background=theme.SURFACE)
    p.setFixedHeight(height)
    p.setMenuEnabled(False)
    p.setMouseEnabled(False, False)
    p.hideButtons()
    for ax in ("left", "bottom"):
        a = p.getAxis(ax)
        a.setPen(pg.mkPen(theme.BORDER_STRONG))
        a.setTextPen(pg.mkPen(theme.TEXT3))
    p.showGrid(y=True, alpha=0.12)
    return p


def date_ticks(p: pg.PlotWidget, labels: list[str], max_ticks: int = 10) -> None:
    step = max(1, -(-len(labels) // max_ticks))
    p.getAxis("bottom").setTicks([[(i, l) for i, l in enumerate(labels) if i % step == 0 or i == len(labels) - 1], []])


def hover(p: pg.PlotWidget, n: int, text: Callable[[int], str | None]) -> None:
    """Info-bulle sur l'élément le plus proche (x = index). La zone réactive couvre toute la colonne."""
    line = pg.InfiniteLine(angle=90, pen=pg.mkPen(theme.BORDER_STRONG, width=1))
    line.hide()
    p.addItem(line, ignoreBounds=True)

    def moved(pos: QPointF):
        if not p.sceneBoundingRect().contains(pos):
            line.hide()
            QToolTip.hideText()
            return
        i = int(round(p.getPlotItem().vb.mapSceneToView(pos).x()))
        t = text(i) if 0 <= i < n else None
        if t:
            line.setPos(i)
            line.show()
            QToolTip.showText(QCursor.pos(), t, p)
        else:
            line.hide()
            QToolTip.hideText()

    p.scene().sigMouseMoved.connect(moved)
    p._hover_line = line  # garde la référence

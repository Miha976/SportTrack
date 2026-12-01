from __future__ import annotations

import pandas as pd
import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QButtonGroup, QFrame, QGridLayout, QHBoxLayout, QLabel, QProgressBar, QPushButton, QScrollArea,
                               QVBoxLayout, QWidget)

from ..services.analytics import fmt_minutes
from ..services.stats import SLEEP_TARGET_MIN, acwr_zone
from ..viewmodels.progress import PERIODS, ProgressViewModel
from . import theme
from .charts import date_ticks, hover, make_plot

ZONE_COLOR = {"optimal": theme.GOOD, "vigilance": theme.WARN, "risque": theme.CRITICAL, "sous-charge": theme.TEXT2}


def _num(v: float | None, unit: str = "") -> str:
    if v is None or pd.isna(v):
        return "—"
    s = f"{v:.2f}".rstrip("0").rstrip(".").replace(".", ",")
    return f"{s} {unit}".strip()


class Card(QFrame):
    def __init__(self, title: str, subtitle: str = ""):
        super().__init__(objectName="card")
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(16, 14, 16, 14)
        self.lay.setSpacing(8)
        self.lay.addWidget(QLabel(title, objectName="h2"))
        self.sub = QLabel(subtitle, objectName="faint")
        self.sub.setWordWrap(True)
        self.lay.addWidget(self.sub)


class Legend(QWidget):
    def __init__(self):
        super().__init__()
        self.lay = QHBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(14)

    def set_items(self, items: list[tuple[str, str]]):
        while self.lay.count():
            w = self.lay.takeAt(0).widget()
            if w:
                w.hide()
                w.deleteLater()
        for label, color in items:
            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(6)
            sw = QLabel()
            sw.setFixedSize(10, 10)
            sw.setStyleSheet(f"background:{color};border-radius:2px;")
            h.addWidget(sw)
            h.addWidget(QLabel(label, objectName="muted"))
            self.lay.addWidget(row)
        self.lay.addStretch(1)


class ProgressPage(QScrollArea):
    def __init__(self, vm: ProgressViewModel):
        super().__init__()
        self.vm = vm
        self.setWidgetResizable(True)
        body = QWidget(objectName="page")
        self.setWidget(body)
        lay = QVBoxLayout(body)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(16)

        head = QHBoxLayout()
        head.addWidget(QLabel("Progression", objectName="h1"), 1)
        self.period = QButtonGroup(self)
        for i, (label, weeks) in enumerate(PERIODS):
            b = QPushButton(label, objectName="seg")
            b.setCheckable(True)
            b.setChecked(weeks == vm.weeks)
            self.period.addButton(b, i)
            head.addWidget(b)
        self.period.idClicked.connect(lambda i: vm.set_period(PERIODS[i][1]))
        lay.addLayout(head)

        # charge hebdo par catégorie
        self.load_card = Card("Charge hebdomadaire par type de séance", "Charge sRPE = durée × RPE, cumulée du lundi au dimanche.")
        self.load_legend = Legend()
        self.load_plot = make_plot(260)
        self.load_card.lay.addWidget(self.load_legend)
        self.load_card.lay.addWidget(self.load_plot)
        lay.addWidget(self.load_card)

        # ACWR
        self.acwr_card = Card("Ratio charge aiguë / chronique",
                              "Charge des 7 derniers jours ÷ moyenne hebdo des 28 derniers jours. Zone verte : 0,8 – 1,3.")
        self.acwr_plot = make_plot(220)
        self.acwr_empty = QLabel(objectName="muted")
        self.acwr_card.lay.addWidget(self.acwr_plot)
        self.acwr_card.lay.addWidget(self.acwr_empty)
        lay.addWidget(self.acwr_card)

        # sommeil
        self.sleep_card = Card("Durée des nuits", "Siestes exclues. Ligne pointillée : objectif de 8 h.")
        self.sleep_plot = make_plot(220)
        self.sleep_empty = QLabel("Aucune nuit sur la période.", objectName="muted")
        self.sleep_card.lay.addWidget(self.sleep_plot)
        self.sleep_card.lay.addWidget(self.sleep_empty)
        lay.addWidget(self.sleep_card)

        # objectifs
        self.goals_card = Card("Objectifs")
        self.goals_grid = QGridLayout()
        self.goals_grid.setHorizontalSpacing(12)
        self.goals_grid.setVerticalSpacing(10)
        self.goals_card.lay.addLayout(self.goals_grid)
        lay.addWidget(self.goals_card)
        lay.addStretch(1)

        vm.changed.connect(self.render)

    # -----
    def render(self):
        if self.vm.dataset is None:
            return
        self._render_load()
        self._render_acwr()
        self._render_sleep()
        self._render_goals()

    def _render_load(self):
        p = self.load_plot
        p.clear()
        wk = self.vm.weekly_load()
        cats = [c for c in theme.CATEGORIES if c in wk.columns and wk[c].sum() > 0]  # ordre fixe du catalogue
        self.load_legend.set_items([(theme.CATEGORIES[c][0], theme.CATEGORIES[c][1]) for c in cats])
        n = len(wk)
        base = [0.0] * n
        xs = list(range(n))
        for c in cats:
            h = wk[c].tolist()
            p.addItem(pg.BarGraphItem(x=xs, y0=base, height=h, width=0.62, brush=pg.mkBrush(theme.CATEGORIES[c][1]),
                                      pen=pg.mkPen(theme.SURFACE, width=2)))  # liseré = séparation entre segments
            base = [b + v for b, v in zip(base, h)]
        p.setXRange(-0.6, max(n, 6) - 0.4, padding=0)
        p.setYRange(0, max(base + [100]) * 1.1, padding=0)
        date_ticks(p, [d.strftime("%d/%m") for d in wk.index])
        rows = wk[cats] if cats else wk

        def tip(i):
            week = wk.index[i]
            lines = [f"<b>Semaine du {week.strftime('%d/%m')}</b> · {int(base[i])}"]
            lines += [f"{theme.CATEGORIES[c][0]} : {int(rows.iloc[i][c])}" for c in cats if rows.iloc[i][c] > 0]
            return "<br>".join(lines)
        hover(p, n, tip)

    def _render_acwr(self):
        p = self.acwr_plot
        p.clear()
        s = self.vm.acwr()
        valid = s["acwr"].notna()
        if not valid.any():
            p.hide()
            avail = self.vm.acwr_available_from()
            self.acwr_empty.setText(
                f"Disponible à partir du {avail.strftime('%d/%m/%Y')} (il faut 4 semaines d'historique pour une charge chronique fiable)."
                if avail else "Aucune séance enregistrée.")
            self.acwr_empty.show()
            return
        p.show()
        self.acwr_empty.hide()
        n = len(s)
        band = pg.LinearRegionItem(values=(0.8, 1.3), orientation="horizontal", movable=False,
                                   brush=pg.mkBrush(10, 172, 35, 28), pen=pg.mkPen(None))
        p.addItem(band)
        for y, c in ((1.5, theme.CRITICAL),):
            p.addItem(pg.InfiniteLine(pos=y, angle=0, pen=pg.mkPen(c, width=1, style=Qt.PenStyle.DashLine)))
        xs = [i for i in range(n) if valid.iloc[i]]
        ys = [float(s["acwr"].iloc[i]) for i in xs]
        p.plot(xs, ys, pen=pg.mkPen(theme.MODULE_COLOR["load"], width=2))
        p.plot([xs[-1]], [ys[-1]], pen=None, symbol="o", symbolSize=9, symbolBrush=theme.MODULE_COLOR["load"],
               symbolPen=pg.mkPen(theme.SURFACE, width=2))
        p.setXRange(-0.5, n - 0.5, padding=0)
        p.setYRange(0, max(2.0, max(ys) * 1.1), padding=0)
        date_ticks(p, [d.strftime("%d/%m") for d in s["date"]], 8)

        def tip(i):
            r = s.iloc[i]
            if pd.isna(r["acwr"]):
                return None
            return (f"<b>{r['date'].strftime('%d/%m')}</b> · ratio {_num(r['acwr'])} ({acwr_zone(r['acwr'])})<br>"
                    f"aiguë {int(r['acute'])} · chronique {int(r['chronic'])}")
        hover(p, n, tip)

    def _render_sleep(self):
        p = self.sleep_plot
        p.clear()
        nights = self.vm.nights()
        sm = self.vm.sleep_summary()
        if not len(nights):
            p.hide()
            self.sleep_empty.show()
            self.sleep_card.sub.setText("Siestes exclues.")
            return
        p.show()
        self.sleep_empty.hide()
        q = f" · qualité moyenne {_num(sm['quality'])}/5" if sm.get("quality") is not None else ""
        self.sleep_card.sub.setText(f"{sm['nights']} nuits · moyenne {fmt_minutes(sm['avg'])} · {sm['below_7h']} sous 7 h{q}. "
                                    "Siestes exclues ; pointillé = objectif 8 h.")
        # axe continu sur la période : les jours sans saisie restent vides
        days = pd.date_range(self.vm.start, self.vm.today).date
        idx = {d: i for i, d in enumerate(days)}
        xs = [idx[d] for d in nights["date"] if d in idx]
        hs = [float(v) / 60 for v in nights["duration_min"]]
        p.addItem(pg.BarGraphItem(x=xs, height=hs, width=0.7, brush=pg.mkBrush(theme.MODULE_COLOR["sleep"]), pen=pg.mkPen(None)))
        p.addItem(pg.InfiniteLine(pos=SLEEP_TARGET_MIN / 60, angle=0, pen=pg.mkPen(theme.TEXT2, width=1, style=Qt.PenStyle.DashLine)))
        p.setXRange(-0.6, len(days) - 0.4, padding=0)
        p.setYRange(0, max(hs + [9]) * 1.05, padding=0)
        date_ticks(p, [d.strftime("%d/%m") for d in days], 8)
        by_x = {x: r for x, r in zip(xs, nights.to_dict("records"))}

        def tip(i):
            r = by_x.get(i)
            if r is None:
                return None
            extra = [f"{r['bedtime']} → {r['wake_time']}"] if r.get("bedtime") and r.get("wake_time") else []
            if r.get("quality") and not pd.isna(r["quality"]):
                extra.append(f"qualité {int(r['quality'])}/5")
            if r.get("awakenings") and not pd.isna(r["awakenings"]):
                extra.append(f"{int(r['awakenings'])} réveil(s)")
            return f"<b>{r['date'].strftime('%a %d/%m')}</b> · {fmt_minutes(r['duration_min'])}<br>" + " · ".join(extra)
        hover(p, len(days), tip)

    def _render_goals(self):
        g = self.goals_grid
        while g.count():
            w = g.takeAt(0).widget()
            if w:
                w.hide()
                w.deleteLater()
        rows = self.vm.goals()
        if not rows:
            g.addWidget(QLabel("Aucun objectif. La création d'objectifs arrive bientôt sur le bureau.", objectName="muted"), 0, 0)
            return
        for r, goal in enumerate(rows):
            title = QLabel(goal.title)
            title.setWordWrap(True)
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setValue(int(goal.progress))
            bar.setTextVisible(False)
            bar.setFixedHeight(8)
            done = goal.progress >= 100
            bar.setStyleSheet(f"QProgressBar{{background:{theme.SURFACE3};border:none;border-radius:4px;}}"
                              f"QProgressBar::chunk{{background:{theme.GOOD if done else theme.MODULE_COLOR['goals']};border-radius:4px;}}")
            val = QLabel(f"{_num(goal.current, goal.unit)} / {_num(goal.target_value, goal.unit)} · {int(goal.progress)} %", objectName="muted")
            status = "terminé" if goal.status != "active" else (
                f"échéance {goal.deadline.strftime('%d/%m/%Y')}" if goal.deadline and not pd.isna(goal.deadline) else "")
            if goal.status == "active" and goal.deadline and not pd.isna(goal.deadline) and goal.deadline < self.vm.today:
                status = f"échéance dépassée ({goal.deadline.strftime('%d/%m')})"
            g.addWidget(title, r, 0)
            g.addWidget(bar, r, 1)
            g.addWidget(val, r, 2, Qt.AlignmentFlag.AlignRight)
            g.addWidget(QLabel(status, objectName="faint"), r, 3)
        g.setColumnStretch(0, 3)
        g.setColumnStretch(1, 4)

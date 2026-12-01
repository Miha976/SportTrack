"""ViewModel Progression : séries prêtes à tracer pour une période donnée."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

import pandas as pd
from PySide6.QtCore import QObject, Signal

from ..models.dataset import Dataset
from ..services import stats

PERIODS = [("4 sem.", 4), ("12 sem.", 12), ("26 sem.", 26), ("Tout", None)]


@dataclass
class GoalRow:
    id: int
    title: str
    unit: str
    current: float | None
    target: float
    progress: float
    deadline: date | None
    status: str
    measurements: pd.DataFrame  # date, value


class ProgressViewModel(QObject):
    changed = Signal()

    def __init__(self, today: date | None = None):
        super().__init__()
        self.dataset: Dataset | None = None
        self.weeks: int | None = 12
        self._today = today

    @property
    def today(self) -> date:
        return self._today or date.today()

    def set_dataset(self, ds: Dataset | None) -> None:
        self.dataset = ds
        self.changed.emit()

    def set_period(self, weeks: int | None) -> None:
        self.weeks = weeks
        self.changed.emit()

    # ----- période
    @property
    def start(self) -> date:
        if self.weeks is None:
            firsts = [stats.first_workout(self.dataset)] if self.dataset else []
            n = self.dataset.nights if self.dataset else None
            if n is not None and len(n):
                firsts.append(min(n["date"]))
            firsts = [d for d in firsts if d]
            return min(firsts) if firsts else self.today
        return stats.monday(self.today) - timedelta(weeks=self.weeks - 1)

    @property
    def days(self) -> int:
        return (self.today - self.start).days + 1

    # ----- séries
    def weekly_load(self) -> pd.DataFrame:
        return stats.weekly_load_by_category(self.dataset, self.start, self.today)

    def acwr(self) -> pd.DataFrame:
        return stats.load_series(self.dataset, self.days, self.today)

    def acwr_available_from(self) -> date | None:
        f = stats.first_workout(self.dataset)
        return f + timedelta(days=stats.MIN_HISTORY_DAYS) if f else None

    def nights(self) -> pd.DataFrame:
        return stats.nights_between(self.dataset, self.start, self.today)

    def sleep_summary(self) -> dict:
        n = self.nights()
        if not len(n):
            return {}
        d = n["duration_min"].astype(float)
        q = n["quality"].dropna().astype(float)
        return {"nights": len(n), "avg": d.mean(), "below_7h": int((d < 420).sum()), "quality": q.mean() if len(q) else None}

    def goals(self) -> list[GoalRow]:
        ds = self.dataset
        g = ds["goals"]
        m = ds["goal_measurements"]
        rows = []
        for rec in g.to_dict("records"):
            meas = m[m["goal_id"] == rec["id"]][["date", "value"]].sort_values("date") if len(m) else pd.DataFrame(columns=["date", "value"])
            cur = stats.goal_current(ds, rec, meas, self.today)
            rows.append(GoalRow(rec["id"], rec["title"], rec.get("unit") or "", cur, float(rec["target_value"]),
                                stats.goal_progress(rec, meas, cur), rec.get("deadline"), rec.get("status") or "active", meas))
        rows.sort(key=lambda r: (r.status != "active", r.deadline or date.max))
        return rows

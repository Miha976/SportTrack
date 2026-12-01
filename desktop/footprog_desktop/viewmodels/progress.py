"""ViewModel Progression : séries prêtes à tracer pour une période donnée."""
from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
from PySide6.QtCore import QObject, Signal

from ..models.dataset import Dataset
from ..models.goal import Goal, goals_from
from ..services import stats

PERIODS = [("4 sem.", 4), ("12 sem.", 12), ("26 sem.", 26), ("Tout", None)]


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

    def goals(self) -> list[Goal]:
        return goals_from(self.dataset, self.today)

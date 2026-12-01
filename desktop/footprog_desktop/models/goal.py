"""Objectifs : modèle, valeur actuelle et avancement (mêmes règles que stats.ts goalCurrent / goalProgress)."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date

import pandas as pd

from .dataset import Dataset

METRICS = {
    "sessions_count": ("Nombre de séances (auto)", "séances"),
    "duration_min": ("Minutes d'entraînement (auto)", "min"),
    "distance_km": ("Distance en km (auto)", "km"),
    "sleep_avg_h": ("Sommeil moyen en h (auto)", "h"),
    "manual": ("Mesure manuelle (test, record…)", ""),
}
STATUSES = {"active": "En cours", "done": "Atteint", "archived": "Archivé"}

# Modèles pour démarrer vite (modifiables avant création)
PRESETS = {
    "3 séances par semaine": dict(metric="sessions_count", period="week", target_value=3, unit="séances"),
    "Dormir 8 h en moyenne": dict(metric="sleep_avg_h", period="week", target_value=8, unit="h"),
    "2 h d'entraînement perso par semaine": dict(metric="duration_min", period="week", target_value=120, unit="min"),
    "VMA (test)": dict(metric="manual", target_value=16, unit="km/h"),
    "Sprint 30 m (chrono)": dict(metric="manual", direction="decrease", target_value=4.3, unit="s"),
    "Contrôles réussis en 60 s (mur)": dict(metric="manual", target_value=40, unit="contrôles"),
}


@dataclass
class Measurement:
    date: date
    value: float
    note: str = ""
    id: int | None = None


@dataclass
class Goal:
    title: str
    metric: str
    target_value: float
    category: str | None = None
    period: str = "week"
    direction: str = "increase"
    baseline_value: float | None = None
    unit: str = ""
    start_date: date = field(default_factory=date.today)
    deadline: date | None = None
    status: str = "active"
    measurements: list[Measurement] = field(default_factory=list)
    id: int | None = None
    # calculés
    current: float | None = None
    progress: float = 0.0

    def fields(self) -> dict:
        return {"title": self.title, "metric": self.metric, "category": self.category, "period": self.period,
                "direction": self.direction, "target_value": self.target_value, "baseline_value": self.baseline_value,
                "unit": self.unit, "start_date": self.start_date.isoformat(),
                "deadline": self.deadline.isoformat() if self.deadline else None, "status": self.status}

    @property
    def overdue(self) -> bool:
        return self.status == "active" and self.deadline is not None and self.deadline < date.today()


def _v(x, default=None):
    return default if x is None or (isinstance(x, float) and math.isnan(x)) else x


def goals_from(ds: Dataset, today: date | None = None) -> list[Goal]:
    from ..services import stats
    today = today or date.today()
    g, m = ds["goals"], ds["goal_measurements"]
    out = []
    for r in g.to_dict("records"):
        rows = m[m["goal_id"] == r["id"]].sort_values(["date", "id"]) if len(m) else pd.DataFrame(columns=["date", "value", "id"])
        meas = [Measurement(x["date"], float(x["value"]), _v(x.get("note"), ""), int(x["id"])) for x in rows.to_dict("records")]
        goal = Goal(r["title"], r["metric"], float(r["target_value"]), _v(r.get("category")), _v(r.get("period"), "week"),
                    _v(r.get("direction"), "increase"), _v(r.get("baseline_value")), _v(r.get("unit"), ""),
                    _v(r.get("start_date"), today), _v(r.get("deadline")), _v(r.get("status"), "active"), meas, int(r["id"]))
        frame = rows[["date", "value"]] if len(rows) else pd.DataFrame(columns=["date", "value"])
        goal.current = stats.goal_current(ds, r, frame, today)
        goal.progress = stats.goal_progress(r, frame, goal.current)
        out.append(goal)
    order = {"active": 0, "done": 1, "archived": 2}
    out.sort(key=lambda x: (order.get(x.status, 3), -(x.id or 0)))
    return out


def progress_with(goal: Goal, extra: Measurement) -> float:
    """Avancement si l'on ajoute cette mesure (pour clore l'objectif automatiquement, comme le mobile)."""
    from ..services import stats
    meas = sorted([*goal.measurements, extra], key=lambda x: x.date)
    frame = pd.DataFrame({"date": [x.date for x in meas], "value": [x.value for x in meas]})
    rec = goal.fields() | {"start_date": goal.start_date, "deadline": goal.deadline}
    cur = float(frame["value"].iloc[-1]) if goal.metric == "manual" else goal.current
    return stats.goal_progress(rec, frame, cur)

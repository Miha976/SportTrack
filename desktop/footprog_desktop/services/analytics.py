"""Indicateurs de la vue d'ensemble, calculés avec services/stats.py (mêmes définitions que le mobile)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

import pandas as pd

from ..models.dataset import Dataset
from .stats import SLEEP_TARGET_MIN, first_workout, load_series, nights_between, session_loads, weekly_load_by_category


@dataclass
class Overview:
    sessions_7d: int
    minutes_7d: int
    load_7d: float
    acwr: float | None
    history_days: int
    sleep_avg_7d: float | None  # minutes
    sleep_debt_7d: float | None  # minutes, nette
    last_night: dict | None
    weekly_load: pd.DataFrame  # colonnes week (lundi), load


def overview(ds: Dataset, today: date | None = None) -> Overview:
    today = today or date.today()
    since7 = today - timedelta(days=6)
    w = ds["workouts"]
    last7 = w[(w["date"] >= since7) & (w["date"] <= today)] if len(w) else w
    first = first_workout(ds)
    last_day = load_series(ds, 1, today).iloc[0]

    n7 = nights_between(ds, since7, today)
    avg = float(n7["duration_min"].mean()) if len(n7) else None
    debt = float((SLEEP_TARGET_MIN - n7["duration_min"].astype(float)).sum()) if len(n7) else None
    nights = ds.nights
    last = nights.sort_values("date").iloc[-1].to_dict() if len(nights) else None

    if first:
        wk = weekly_load_by_category(ds, first, today).sum(axis=1)
        weekly = pd.DataFrame({"week": wk.index, "load": wk.values})
    else:
        weekly = pd.DataFrame(columns=["week", "load"])

    return Overview(len(last7), int(last7["duration_min"].fillna(0).sum()) if len(last7) else 0,
                    float(session_loads(last7).sum()) if len(last7) else 0.0,
                    None if pd.isna(last_day["acwr"]) else float(last_day["acwr"]),
                    (today - first).days if first else 0, avg, max(debt, 0) if debt is not None else None, last, weekly)


def fmt_minutes(m: float | None) -> str:
    if m is None:
        return "—"
    m = int(round(m))
    return f"{m // 60} h {m % 60:02d}"

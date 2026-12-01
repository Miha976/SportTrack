"""Indicateurs de la vue d'ensemble — mêmes définitions que le mobile (stats.ts) :
charge sRPE = durée × RPE ; ACWR calculé seulement après 27 jours d'historique ; siestes hors stats de nuit."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

import pandas as pd

from ..models.dataset import Dataset

MIN_HISTORY_DAYS = 27
SLEEP_TARGET_MIN = 8 * 60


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


def _load(w: pd.DataFrame) -> pd.Series:
    return w["duration_min"].fillna(0).astype(float) * w["rpe"].fillna(0).astype(float)


def overview(ds: Dataset, today: date | None = None) -> Overview:
    today = today or date.today()
    w = ds["workouts"].copy()
    w = w[w["date"].notna()] if len(w) else w
    since7 = today - timedelta(days=6)
    last7 = w[(w["date"] >= since7) & (w["date"] <= today)] if len(w) else w
    load7 = float(_load(last7).sum()) if len(last7) else 0.0

    history = (today - min(w["date"])).days if len(w) else 0
    acwr = None
    if len(w) and history >= MIN_HISTORY_DAYS:
        since28 = today - timedelta(days=27)
        last28 = w[(w["date"] >= since28) & (w["date"] <= today)]
        chronic = float(_load(last28).sum()) / 4
        acwr = round(load7 / chronic, 2) if chronic > 0 else None

    nights = ds.nights
    n7 = nights[(nights["date"] >= since7) & (nights["date"] <= today)] if len(nights) else nights
    avg = float(n7["duration_min"].mean()) if len(n7) else None
    debt = float((SLEEP_TARGET_MIN - n7["duration_min"].astype(float)).sum()) if len(n7) else None
    last = nights.sort_values("date").iloc[-1].to_dict() if len(nights) else None

    if len(w):
        tmp = pd.DataFrame({"date": pd.to_datetime(w["date"]), "load": _load(w)})
        tmp["week"] = (tmp["date"] - pd.to_timedelta(tmp["date"].dt.weekday, unit="D")).dt.date
        weekly = tmp.groupby("week", as_index=False)["load"].sum()
    else:
        weekly = pd.DataFrame(columns=["week", "load"])

    return Overview(len(last7), int(last7["duration_min"].fillna(0).sum()) if len(last7) else 0, load7, acwr,
                    history, avg, max(debt, 0) if debt is not None else None, last, weekly)


def fmt_minutes(m: float | None) -> str:
    if m is None:
        return "—"
    m = int(round(m))
    return f"{m // 60} h {m % 60:02d}"

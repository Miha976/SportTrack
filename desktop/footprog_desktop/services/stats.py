"""Port Python de frontend/src/services/local/stats.ts — mêmes règles, mêmes résultats.
- charge d'une séance = durée × RPE (RPE par défaut selon la catégorie s'il manque) ;
- ACWR quotidien = charge 7 j / (charge 28 j / 4), calculé seulement 27 jours après la 1re séance ;
- sommeil : nuits uniquement (les siestes sont exclues)."""
from __future__ import annotations

from datetime import date, timedelta

import pandas as pd

from ..models.dataset import Dataset

DEFAULT_RPE = {"footing": 4, "fractionne": 8, "renforcement": 6, "appuis": 7, "technique_mur": 5,
               "collectif": 6, "match": 8, "recuperation": 2}
MIN_HISTORY_DAYS = 27
SLEEP_TARGET_MIN = 8 * 60


def session_loads(w: pd.DataFrame) -> pd.Series:
    if not len(w):
        return pd.Series(dtype=float)
    rpe = w["rpe"].astype(float)
    rpe = rpe.where(rpe.notna() & (rpe > 0), w["category"].map(DEFAULT_RPE).fillna(5).astype(float))
    return (w["duration_min"].fillna(0).astype(float) * rpe).round(1)


def monday(d: date) -> date:
    return d - timedelta(days=d.weekday())


def first_workout(ds: Dataset) -> date | None:
    w = ds["workouts"]
    return min(w["date"].dropna()) if len(w) and w["date"].notna().any() else None


def load_series(ds: Dataset, days: int, today: date) -> pd.DataFrame:
    """Une ligne par jour : load, acute (7 j), chronic (28 j / 4), acwr (None si historique insuffisant)."""
    w = ds["workouts"]
    daily: dict[date, float] = {}
    if len(w):
        for d, l in zip(w["date"], session_loads(w)):
            if d is not None and not pd.isna(d):
                daily[d] = daily.get(d, 0.0) + float(l)
    first = first_workout(ds)
    rows = []
    for i in range(days):
        d = today - timedelta(days=days - 1 - i)
        vals = [daily.get(d - timedelta(days=k), 0.0) for k in range(28)]
        acute, chronic = sum(vals[:7]), sum(vals) / 4
        ok = first is not None and first + timedelta(days=MIN_HISTORY_DAYS) <= d
        rows.append({"date": d, "load": round(daily.get(d, 0.0), 1), "acute": round(acute, 1), "chronic": round(chronic, 1),
                     "acwr": round(acute / chronic, 2) if chronic > 0 and ok else None})
    return pd.DataFrame(rows)


def acwr_zone(a: float | None) -> str:
    if a is None or pd.isna(a):
        return "inconnu"
    if a < 0.8:
        return "sous-charge"
    if a <= 1.3:
        return "optimal"
    if a <= 1.5:
        return "vigilance"
    return "risque"


def weekly_load_by_category(ds: Dataset, start: date, today: date) -> pd.DataFrame:
    """Index = lundis de start à today (semaines vides incluses), colonnes = catégories, valeurs = charge."""
    weeks = pd.date_range(monday(start), monday(today), freq="7D").date
    w = ds["workouts"]
    if not len(w):
        return pd.DataFrame(index=weeks)
    df = pd.DataFrame({"week": [monday(d) for d in w["date"]], "category": w["category"], "load": session_loads(w)})
    df = df[(df["week"] >= weeks[0]) & (df["week"] <= weeks[-1])]
    return df.pivot_table(index="week", columns="category", values="load", aggfunc="sum").reindex(weeks).fillna(0)


def nights_between(ds: Dataset, start: date, end: date) -> pd.DataFrame:
    n = ds.nights
    if not len(n):
        return n
    return n[(n["date"] >= start) & (n["date"] <= end)].sort_values("date")


def goal_current(ds: Dataset, g: dict, measurements: pd.DataFrame, today: date) -> float | None:
    metric = g.get("metric")
    if metric == "manual":
        return float(measurements.sort_values("date")["value"].iloc[-1]) if len(measurements) else g.get("baseline_value")
    start = monday(today) if g.get("period") == "week" else g.get("start_date")
    if metric == "sleep_avg_h":
        n = nights_between(ds, today - timedelta(days=6) if g.get("period") == "week" else start, today)
        return round(float(n["duration_min"].mean()) / 60, 2) if len(n) else None
    w = ds["workouts"]
    if len(w):
        w = w[(w["date"] >= start) & (w["date"] <= today)]
        if g.get("category"):
            w = w[w["category"] == g["category"]]
    if metric == "sessions_count":
        return float(len(w))
    if metric == "duration_min":
        return round(float(w["duration_min"].fillna(0).sum()) if len(w) else 0.0, 1)
    if metric == "distance_km":
        return round(float(w["distance_km"].fillna(0).sum()) if len(w) else 0.0, 2)
    return None


def goal_progress(g: dict, measurements: pd.DataFrame, cur: float | None) -> float:
    if cur is None:
        return 0.0
    target = float(g["target_value"])
    base = g.get("baseline_value")
    base = None if base is None or pd.isna(base) else float(base)
    if g.get("direction") == "decrease":
        if base is None:
            base = float(measurements.sort_values("date")["value"].iloc[0]) if len(measurements) else cur
        span = base - target
        pct = (base - cur) / span * 100 if span else (100 if cur <= target else 0)
    else:
        base = base or 0.0
        span = target - base
        pct = (cur - base) / span * 100 if span else 100
    return round(max(0.0, min(100.0, pct)), 1)

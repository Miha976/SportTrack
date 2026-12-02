"""Faits : indicateurs calculés sur les données pour un jour donné. Les règles ne lisent que cet objet."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, timedelta

import pandas as pd

from footprog_desktop.models.dataset import Dataset
from footprog_desktop.models.program import Program, programs_from
from footprog_desktop.services import stats

INTENSE_CATS = {"fractionne", "appuis", "match"}


@dataclass
class PlannedDay:
    date: date
    titles: list[str]
    intense: bool
    club: bool
    match: bool


@dataclass
class Facts:
    today: date
    history_days: int = 0
    sessions_7d: int = 0
    training_days_7d: int = 0
    categories_7d: set[str] = field(default_factory=set)
    load_7d: float = 0.0
    load_prev3_avg: float | None = None  # moyenne des 3 périodes de 7 jours précédentes
    daily_loads_7d: list[float] = field(default_factory=list)
    monotony: float | None = None
    acwr: float | None = None
    acwr_ewma: float | None = None
    acwr_series_10d: list[float | None] = field(default_factory=list)
    missing_rpe: list[dict] = field(default_factory=list)
    exercises_done_7d: set[str] = field(default_factory=set)  # en minuscules
    program: Program | None = None
    program_exercises: set[str] = field(default_factory=set)  # en minuscules
    program_week: int | None = None
    deload_week: bool = False
    plan: list[PlannedDay] = field(default_factory=list)  # aujourd'hui → J+7
    match_day: int | None = None
    club_days: set[int] = field(default_factory=set)
    next_match: date | None = None
    last_match: date | None = None
    sleep_avg_7d_h: float | None = None
    nights_below_7h_7d: int = 0
    nights_7d: int = 0
    wellness_today: dict | None = None
    wellness_scores: list[tuple[date, int]] = field(default_factory=list)  # 28 j
    pains_today: list[dict] = field(default_factory=list)
    pain_days_7d: dict[str, list[tuple[date, int]]] = field(default_factory=dict)  # zone → [(date, intensité)]
    injuries: list[dict] = field(default_factory=list)

    # ----- aides pour les règles
    def pain(self, zone: str) -> int:
        return max((p["intensity"] for p in self.pains_today if p.get("zone") == zone), default=0)

    @property
    def worst_pain(self) -> dict | None:
        return max(self.pains_today, key=lambda p: p.get("intensity", 0), default=None)

    def did(self, *words: str) -> bool:
        return any(any(w in e for w in words) for e in self.exercises_done_7d)

    def in_program(self, *words: str) -> bool:
        return any(any(w in e for w in words) for e in self.program_exercises)

    def injured_before(self, zone: str) -> bool:
        return any(i.get("zone") == zone for i in self.injuries)

    def days_to_match(self) -> int | None:
        return (self.next_match - self.today).days if self.next_match else None


def _v(x, default=None):
    return default if x is None or (isinstance(x, float) and math.isnan(x)) else x


def _ewma_acwr(daily: list[float]) -> float | None:
    """EWMA (Williams et al. 2017) : λ = 2 / (N + 1), N = 7 (aigu) et 28 (chronique)."""
    if not daily:
        return None
    la, lc = 2 / 8, 2 / 29
    a = c = daily[0]
    for x in daily[1:]:
        a = x * la + (1 - la) * a
        c = x * lc + (1 - lc) * c
    return round(a / c, 2) if c > 0 else None


def compute_facts(ds: Dataset, today: date) -> Facts:
    f = Facts(today=today)
    since7 = today - timedelta(days=6)
    w = ds["workouts"]
    w = w[w["date"].notna() & (w["date"] <= today)] if len(w) else w
    first = stats.first_workout(ds)
    f.history_days = (today - first).days if first else 0

    if len(w):
        loads = stats.session_loads(w)
        w = w.assign(load=loads.values)
        last7 = w[w["date"] >= since7]
        f.sessions_7d = len(last7)
        f.training_days_7d = last7["date"].nunique()
        f.categories_7d = set(last7["category"])
        f.load_7d = float(last7["load"].sum())
        daily = {d: float(x) for d, x in w.groupby("date")["load"].sum().items()}
        f.daily_loads_7d = [daily.get(since7 + timedelta(days=i), 0.0) for i in range(7)]
        sd = pd.Series(f.daily_loads_7d).std(ddof=0)
        f.monotony = round(float(pd.Series(f.daily_loads_7d).mean() / sd), 2) if sd > 0 else None
        if f.history_days >= 27:
            prev = [sum(daily.get(today - timedelta(days=7 * k + i), 0.0) for i in range(7)) for k in (1, 2, 3)]
            f.load_prev3_avg = sum(prev) / 3
        series = stats.load_series(ds, 10, today)
        f.acwr_series_10d = [None if pd.isna(x) else float(x) for x in series["acwr"]]
        f.acwr = f.acwr_series_10d[-1]
        if first and f.history_days >= 27:
            days = [daily.get(first + timedelta(days=i), 0.0) for i in range(f.history_days + 1)]
            f.acwr_ewma = _ewma_acwr(days)
        recent = w[w["date"] >= today - timedelta(days=2)]
        f.missing_rpe = [r for r in recent.to_dict("records") if _v(r.get("rpe")) in (None, 0)]
        for r in last7.to_dict("records"):
            for e in (r.get("exercises_done") or []):
                f.exercises_done_7d.add(str(e).lower())
        matches = w[w["category"] == "match"]
        if len(matches):
            f.last_match = max(matches["date"])

    # Programme actif : semaine type, calendrier fixe, séances des 8 prochains jours
    active = [p for p in programs_from(ds) if p.active]
    if active:
        p = active[0]
        f.program = p
        f.program_exercises = {str(e.get("name", "")).lower() for s in p.sessions for e in s.exercises}
        f.match_day, f.club_days = p.match_day, set(p.collective_days)
        if p.start_date <= today <= p.end_date:
            f.program_week = (today - p.start_date).days // 7 + 1
            f.deload_week = p.deload_every > 0 and f.program_week % p.deload_every == 0
        for i in range(8):
            d = today + timedelta(days=i)
            wd = d.weekday()
            inside = p.start_date <= d <= p.end_date
            sess = [s for s in p.sessions if s.day_of_week == wd] if inside else []
            f.plan.append(PlannedDay(d, [s.title for s in sess], any(s.intensity == "elevee" for s in sess),
                                     wd in f.club_days, wd == f.match_day))
        if f.match_day is not None:
            f.next_match = today + timedelta(days=(f.match_day - today.weekday()) % 7)
            last = today - timedelta(days=(today.weekday() - f.match_day) % 7)
            if last < today and (f.last_match is None or last > f.last_match):
                f.last_match = last

    # Sommeil (nuits seulement)
    nights = stats.nights_between(ds, since7, today)
    if len(nights):
        mins = nights["duration_min"].astype(float)
        f.sleep_avg_7d_h = round(float(mins.mean()) / 60, 2)
        f.nights_below_7h_7d = int((mins < 420).sum())
        f.nights_7d = len(nights)

    # Bien-être et douleurs
    wl = ds["wellness"] if "wellness" in ds.tables else pd.DataFrame()
    if len(wl):
        wl = wl[wl["date"].notna()].sort_values(["date", "id"])
        latest = wl.drop_duplicates("date", keep="last")
        for r in latest[latest["date"] >= today - timedelta(days=27)].to_dict("records"):
            vals = [_v(r.get(k)) for k in ("sleep", "energy", "muscles", "mood")]
            if all(v is not None for v in vals):
                f.wellness_scores.append((r["date"], int(sum(vals))))
            if r["date"] >= since7:
                for p in (r.get("pains") or []):
                    if p.get("intensity", 0) > 0:
                        f.pain_days_7d.setdefault(p["zone"], []).append((r["date"], int(p["intensity"])))
            if r["date"] == today:
                f.wellness_today = r
                f.pains_today = [p for p in (r.get("pains") or []) if p.get("intensity", 0) > 0]
    inj = ds["injuries"] if "injuries" in ds.tables else pd.DataFrame()
    f.injuries = inj.to_dict("records") if len(inj) else []
    return f

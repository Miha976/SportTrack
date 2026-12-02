"""Modèle : un jeu de données = une table pandas par table Supabase (mêmes colonnes).
Les calculs (progression, charge, sommeil…) partent de ces DataFrames."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

import pandas as pd

from ..config import TABLES

# Colonnes attendues (sous-ensemble utile ; les colonnes en plus sont gardées).
COLUMNS: dict[str, list[str]] = {
    "exercises": ["id", "name", "category", "description", "default_sets", "default_reps", "default_duration_s", "is_custom"],
    "goals": ["id", "title", "metric", "category", "period", "direction", "target_value", "baseline_value", "unit", "start_date", "deadline", "status"],
    "goal_measurements": ["id", "goal_id", "date", "value", "note"],
    "programs": ["id", "name", "description", "start_date", "weeks", "progression_pct", "deload_every", "active", "collective_days", "match_day"],
    "program_sessions": ["id", "program_id", "day_of_week", "category", "title", "duration_min", "intensity", "content", "exercises"],
    "workouts": ["id", "date", "category", "title", "duration_min", "distance_km", "avg_hr", "max_hr", "calories", "rpe", "notes", "source", "external_id", "program_session_id", "details", "exercises_done"],
    "sleep_entries": ["id", "date", "kind", "bedtime", "wake_time", "duration_min", "quality", "deep_min", "rem_min", "light_min", "awake_min", "awakenings", "resting_hr", "hrv_ms", "source"],
    "suggestions": ["id", "key", "rule", "source", "category", "priority", "title", "reason", "actions", "metrics", "created_at", "valid_until", "status", "status_at"],
    "wellness": ["id", "date", "sleep", "energy", "muscles", "mood", "pains", "note"],
    "injuries": ["id", "zone", "side", "date", "days_out", "rehab", "note"],
    "knowledge_reviews": ["id", "fiche_id", "status", "fiche_hash", "note", "overrides"],
}
DATE_COLUMNS = {"goals": ["start_date", "deadline"], "goal_measurements": ["date"], "programs": ["start_date"],
                "workouts": ["date"], "sleep_entries": ["date"], "suggestions": ["valid_until"],
                "wellness": ["date"], "injuries": ["date"]}


def frame(table: str, rows: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(rows)
    for c in COLUMNS[table]:
        if c not in df.columns:
            df[c] = None
    for c in DATE_COLUMNS.get(table, []):
        # date Python ou None (jamais NaT, qui ne se compare pas aux dates)
        df[c] = pd.Series([x.date() if pd.notna(x) else None for x in pd.to_datetime(df[c], errors="coerce")],
                          index=df.index, dtype=object)
    if table == "sleep_entries":
        df["kind"] = df["kind"].fillna("night")  # anciennes données sans type = nuit
    return df.sort_values("id").reset_index(drop=True) if len(df) else df


@dataclass
class Dataset:
    tables: dict[str, pd.DataFrame]
    source: str  # « compte x@y » ou chemin de la sauvegarde
    loaded_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    missing_tables: list[str] = field(default_factory=list)  # tables absentes de la base (migration non appliquée)

    @classmethod
    def from_rows(cls, rows: dict[str, list[dict]], source: str) -> "Dataset":
        return cls({t: frame(t, rows.get(t, [])) for t in TABLES}, source)

    def __getitem__(self, table: str) -> pd.DataFrame:
        return self.tables[table]

    @property
    def nights(self) -> pd.DataFrame:
        s = self["sleep_entries"]
        return s[s["kind"] == "night"] if len(s) else s

    @property
    def naps(self) -> pd.DataFrame:
        s = self["sleep_entries"]
        return s[s["kind"] == "nap"] if len(s) else s

    def counts(self) -> dict[str, int]:
        return {
            "séances": len(self["workouts"]), "nuits": len(self.nights), "siestes": len(self.naps),
            "objectifs": len(self["goals"]), "programmes": len(self["programs"]),
        }

    @property
    def empty(self) -> bool:
        return not any(len(self[t]) for t in ("workouts", "sleep_entries", "goals", "programs"))


def flatten_backup(state: dict) -> dict[str, list[dict]]:
    """Sauvegarde JSON de l'app mobile (objets imbriqués) → lignes de tables, comme supabaseMapping.ts."""
    d = state.get("data", state)
    goals = d.get("goals", [])
    programs = d.get("programs", [])
    return {
        "exercises": [e for e in d.get("exercises", []) if e.get("is_custom")],
        "goals": [{k: v for k, v in g.items() if k != "measurements"} for g in goals],
        "goal_measurements": [{**m, "goal_id": g["id"]} for g in goals for m in g.get("measurements", [])],
        "programs": [{k: v for k, v in p.items() if k != "sessions"} for p in programs],
        "program_sessions": [{**s, "program_id": p["id"]} for p in programs for s in p.get("sessions", [])],
        "workouts": d.get("workouts", []),
        "sleep_entries": d.get("sleep", []),
        "suggestions": d.get("suggestions", []),
        "wellness": d.get("wellness", []),
        "injuries": d.get("injuries", []),
    }

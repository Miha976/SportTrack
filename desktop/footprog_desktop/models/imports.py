"""Préparation d'un import : chaque élément lu dans un fichier reçoit un statut (nouveau, déjà importé,
doublon probable) et des champs modifiables avant l'écriture."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from .dataset import Dataset

NEW, IMPORTED, MAYBE_DUP, NIGHT_EXISTS = "nouveau", "déjà importé", "doublon ?", "nuit déjà saisie"


@dataclass
class ActivityItem:
    file: str
    data: dict  # sortie du parseur
    category: str
    title: str
    rpe: int | None = None
    status: str = NEW
    hint: str = ""
    selected: bool = True

    def row(self) -> dict:
        d = self.data
        return {"date": d["date"].isoformat(), "category": self.category, "title": self.title,
                "duration_min": d["duration_min"], "distance_km": d.get("distance_km"), "avg_hr": d.get("avg_hr"),
                "max_hr": d.get("max_hr"), "calories": d.get("calories"), "rpe": self.rpe, "notes": "",
                "source": d["source"], "external_id": d["external_id"], "details": d.get("details") or {}}


@dataclass
class SleepItem:
    data: dict
    status: str = NEW
    selected: bool = True

    def row(self) -> dict:
        d = self.data
        return {**{k: v for k, v in d.items() if k != "date"}, "date": d["date"].isoformat(), "source": "csv"}


@dataclass
class ImportBatch:
    activities: list[ActivityItem] = field(default_factory=list)
    sleep: list[SleepItem] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def classify_activities(items: list[ActivityItem], ds: Dataset) -> None:
    w = ds["workouts"]
    known = set(w["external_id"].dropna()) if len(w) else set()
    seen: set[str] = set()
    for it in items:
        ext = it.data["external_id"]
        if ext in known or ext in seen:
            it.status, it.selected, it.hint = IMPORTED, False, "ce fichier a déjà été importé"
        else:
            # séance saisie à la main le même jour, de durée proche → probablement la même
            same = w[(w["date"] == it.data["date"]) & w["external_id"].isna()] if len(w) else w
            close = [r for r in same.to_dict("records") if abs(float(r["duration_min"] or 0) - it.data["duration_min"]) <= 15]
            if close:
                r = close[0]
                it.status, it.selected = MAYBE_DUP, False
                it.hint = f"déjà saisie : « {r['title'] or r['category']} », {int(r['duration_min'])} min"
        seen.add(ext)


def classify_sleep(items: list[SleepItem], ds: Dataset) -> None:
    nights = set(ds.nights["date"]) if len(ds.nights) else set()
    seen: set[date] = set()
    for it in items:
        d = it.data
        if d["kind"] == "night" and (d["date"] in nights or d["date"] in seen):
            it.status, it.selected = NIGHT_EXISTS, False  # une seule nuit par date (contrainte de la base)
        if d["kind"] == "night":
            seen.add(d["date"])

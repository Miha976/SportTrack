"""Programmes : modèle et générateur de semaine type.
Le générateur est le même que backend/app/services/generator.py et frontend/.../generator.ts (mêmes règles de placement)."""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta

import pandas as pd

from .dataset import Dataset

DAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
DAYS_SHORT = ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"]
INTENSITIES = {"faible": "Faible", "moderee": "Modérée", "elevee": "Élevée"}
LEVELS = {"debutant": "Débutant", "intermediaire": "Intermédiaire", "avance": "Avancé"}
HARD = {"fractionne", "appuis"}
LEVEL_FACTOR = {"debutant": 0.75, "intermediaire": 1.0, "avance": 1.25}


@dataclass
class ProgramSession:
    day_of_week: int
    category: str
    title: str
    duration_min: int = 30
    intensity: str = "moderee"
    content: str = ""
    exercises: list[dict] = field(default_factory=list)
    id: int | None = None

    def row(self) -> dict:
        d = asdict(self)
        d.pop("id")
        return d


@dataclass
class Program:
    name: str
    start_date: date
    weeks: int = 6
    progression_pct: float = 5.0
    deload_every: int = 4
    active: bool = True
    description: str = ""
    sessions: list[ProgramSession] = field(default_factory=list)
    id: int | None = None
    collective_days: list[int] = field(default_factory=list)  # entraînements club (0 = lundi)
    match_day: int | None = None

    def fields(self) -> dict:
        return {"name": self.name, "description": self.description, "start_date": self.start_date.isoformat(),
                "weeks": self.weeks, "progression_pct": self.progression_pct, "deload_every": self.deload_every, "active": self.active,
                "collective_days": sorted(set(self.collective_days)), "match_day": self.match_day}

    def warnings(self) -> list[str]:
        """Conflits entre séances intenses et calendrier fixe (mêmes principes que le générateur)."""
        out = []
        coll = set(self.collective_days)
        for s in self.sessions:
            if s.intensity != "elevee":
                continue
            d = s.day_of_week
            day = DAYS[d].capitalize()
            if self.match_day is not None and d == (self.match_day - 1) % 7:
                out.append(f"{day} : séance intense la veille du match — préfère une activation légère.")
            elif self.match_day is not None and d == (self.match_day + 1) % 7:
                out.append(f"{day} : séance intense au lendemain du match — c'est un jour de récupération.")
            elif d == self.match_day or d in coll:
                out.append(f"{day} : séance intense le même jour qu'un {'match' if d == self.match_day else 'entraînement club'}.")
            elif (d + 1) % 7 in coll:
                out.append(f"{day} : séance intense la veille d'un entraînement club — garde au moins 24 h d'écart "
                           "(par ex. le matin ou en début d'après-midi) ou allège la séance.")
        intense = sorted({s.day_of_week for s in self.sessions if s.intensity == "elevee"})
        for a in intense:
            if (a + 1) % 7 in intense:
                out.append(f"{DAYS[a].capitalize()} et {DAYS[(a + 1) % 7]} : deux séances intenses d'affilée.")
        return out

    @property
    def end_date(self) -> date:
        return self.start_date + timedelta(days=self.weeks * 7 - 1)

    def week_plan(self) -> list[dict]:
        """Une ligne par semaine : facteur de progression (décharge à 60 %) et minutes prévues, comme plannedSessions()."""
        base = sum(s.duration_min for s in self.sessions)
        out = []
        for w in range(1, self.weeks + 1):
            deload = self.deload_every > 0 and w % self.deload_every == 0
            factor = (1 + self.progression_pct / 100) ** (w - 1) * (0.6 if deload else 1)
            minutes = sum(math.floor(s.duration_min * factor / 5 + 0.5) * 5 or 5 for s in self.sessions)  # Math.round du JS
            start = self.start_date + timedelta(weeks=w - 1)
            out.append({"week": w, "start": start, "deload": deload, "factor": factor, "minutes": minutes, "base": base})
        return out


def _clean(v, default=None):
    return default if v is None or (isinstance(v, float) and math.isnan(v)) else v


def programs_from(ds: Dataset) -> list[Program]:
    p, s = ds["programs"], ds["program_sessions"]
    out = []
    for r in p.to_dict("records"):
        rows = s[s["program_id"] == r["id"]].to_dict("records") if len(s) else []
        sessions = [ProgramSession(int(x["day_of_week"]), x["category"], x["title"], int(_clean(x["duration_min"], 30)),
                                   _clean(x["intensity"], "moderee"), _clean(x["content"], ""),
                                   list(_clean(x["exercises"], []) or []), int(x["id"])) for x in rows]
        sessions.sort(key=lambda x: (x.day_of_week, x.id or 0))
        coll = r.get("collective_days")
        match = _clean(r.get("match_day"))
        out.append(Program(r["name"], r["start_date"], int(_clean(r["weeks"], 6)), float(_clean(r["progression_pct"], 5)),
                           int(_clean(r["deload_every"], 4)), bool(_clean(r["active"], False)), _clean(r["description"], ""),
                           sessions, int(r["id"]), [int(x) for x in coll] if isinstance(coll, (list, tuple)) else [],
                           int(match) if match is not None else None))
    out.sort(key=lambda x: (not x.active, -(x.id or 0)))
    return out


# ----------------------------------------------------------------- générateur

@dataclass
class GenerateRequest:
    name: str
    start_date: date
    weeks: int = 6
    available_days: list[int] = field(default_factory=lambda: [0, 2, 4])
    collective_days: list[int] = field(default_factory=list)
    match_day: int | None = 6
    focus: list[str] = field(default_factory=lambda: ["fractionne", "renforcement", "appuis", "technique_mur", "footing"])
    level: str = "intermediaire"
    max_session_min: int = 60


def _template(cat: str, level: str, max_min: int) -> dict:
    f = LEVEL_FACTOR[level]
    reps = lambda n: max(1, round(n * f))  # noqa: E731  (round = arrondi bancaire, comme le backend et le TS)
    t = {
        "footing": dict(
            title="Footing endurance fondamentale", intensity="faible", duration=round(35 * f),
            content="Allure conversationnelle (~65-75 % FC max). Finir par 4 lignes droites progressives.",
            exercises=[{"name": "Footing continu", "duration_s": int(35 * f * 60)}, {"name": "Lignes droites 80 m", "reps": 4}]),
        "fractionne": dict(
            title="Intermittent court 30/30", intensity="elevee", duration=40,
            content=f"Échauffement 12 min. {reps(2)} blocs de {reps(8)} × 30 s à 100-105 % VMA / 30 s récup trottinée, "
                    "3 min entre blocs. Retour au calme 8 min.",
            exercises=[{"name": "30/30 à 100 % VMA", "sets": reps(2), "reps": reps(8)}]),
        "renforcement": dict(
            title="Renforcement footballeur", intensity="moderee", duration=round(35 * f),
            content="Circuit, 40 s effort / 20 s repos. Priorité ischios (Nordic) et adducteurs (Copenhague) pour la prévention des blessures.",
            exercises=[{"name": "Nordic hamstring", "sets": 3, "reps": reps(5)},
                       {"name": "Copenhague (adducteurs)", "sets": 3, "duration_s": 20},
                       {"name": "Squat bulgare", "sets": 3, "reps": reps(8)},
                       {"name": "Gainage frontal + latéral", "sets": 3, "duration_s": 40},
                       {"name": "Mollets unipodal", "sets": 3, "reps": reps(15)}]),
        "appuis": dict(
            title="Appuis & vitesse", intensity="elevee", duration=30,
            content="Échauffement dynamique 10 min. Qualité > quantité : récupération complète entre répétitions.",
            exercises=[{"name": "Échelle de rythme (variantes)", "sets": reps(6), "note": "pieds rapides"},
                       {"name": "Pas chassés + changement de direction", "reps": reps(6)},
                       {"name": "Sprints 10-20 m départ varié", "reps": reps(8)},
                       {"name": "Pliométrie : sauts latéraux", "sets": 3, "reps": reps(8)}]),
        "technique_mur": dict(
            title="Contrôle orienté au mur", intensity="moderee", duration=30,
            content="Passe contre le mur, contrôle orienté vers un plot à 45°, relance. Alterner pieds et surfaces. "
                    "Pression : chrono ou contrôle en 2 touches max.",
            exercises=[{"name": "Passes 1 touche pied faible/fort", "sets": 4, "duration_s": 60},
                       {"name": "Contrôle orienté + conduite vers plot", "sets": 4, "reps": reps(10)},
                       {"name": "Contrôle aérien (balle haute) + enchaînement", "sets": 3, "reps": reps(8)},
                       {"name": "Défi : contrôles réussis en 60 s", "sets": 2, "duration_s": 60}]),
        "recuperation": dict(
            title="Récupération & mobilité", intensity="faible", duration=25,
            content="Mobilité hanches/chevilles, étirements doux, auto-massage au rouleau. Respiration lente pour finir.",
            exercises=[{"name": "Rouleau : quadriceps, ischios, mollets", "duration_s": 300},
                       {"name": "Mobilité hanches (90/90)", "sets": 2, "duration_s": 60},
                       {"name": "Étirements statiques doux", "duration_s": 420},
                       {"name": "Respiration diaphragmatique", "duration_s": 180}]),
    }[cat]
    t["duration"] = min(int(round(t["duration"] / 5) * 5), max_min)
    return t


def _session(day: int, cat: str, level: str, max_min: int, **override) -> ProgramSession:
    t = _template(cat, level, max_min)
    t.update(override)
    return ProgramSession(day, cat, t["title"], t["duration"], t["intensity"], t["content"], t["exercises"])


def generate_week(req: GenerateRequest) -> tuple[list[ProgramSession], list[str]]:
    notes: list[str] = []
    sessions: list[ProgramSession] = []
    match = req.match_day
    collective = set(req.collective_days)
    busy = collective | ({match} if match is not None else set())
    free = [d for d in sorted(set(req.available_days)) if d not in busy]
    after = (match + 1) % 7 if match is not None else None
    before = (match - 1) % 7 if match is not None else None
    hard_days: set[int] = set()
    used: set[int] = set()

    def neighbours(d: int) -> set[int]:
        return {(d - 1) % 7, (d + 1) % 7}

    rec_day = after if after in free else (free[0] if len(free) >= 4 else None)
    if rec_day is not None:
        sessions.append(_session(rec_day, "recuperation", req.level, req.max_session_min))
        used.add(rec_day)
        if rec_day == after:
            notes.append("Récupération placée au lendemain du match.")
    if before in free and before not in used:
        sessions.append(_session(before, "technique_mur", req.level, req.max_session_min, title="Activation veille de match",
                                 duration=20, intensity="faible",
                                 content="Touches de balle au mur, rythme vif mais court. Aucune fatigue."))
        used.add(before)
        notes.append("Veille de match : activation légère uniquement.")

    cap = {"debutant": 4, "intermediaire": 5, "avance": 6}[req.level]
    unplaced: list[str] = []
    for cat in req.focus:
        if cat in {"recuperation", "collectif", "match"}:
            continue
        if len(used) >= cap:
            notes.append(f"« {cat} » non planifié : volume hebdo max atteint pour ton niveau.")
            continue
        cands = [d for d in free if d not in used]
        if cat in HARD:
            cands = [d for d in cands if d not in (before, after) and not (neighbours(d) & hard_days)
                     and not (neighbours(d) & collective)] or \
                    [d for d in cands if d not in (before, after) and not (neighbours(d) & hard_days)]
        if not cands:
            unplaced.append(cat)
            continue
        if cat in HARD and match is not None:
            cands.sort(key=lambda d: -min((match - d) % 7, (d - match) % 7))
        d = cands[0]
        sessions.append(_session(d, cat, req.level, req.max_session_min))
        used.add(d)
        if cat in HARD:
            hard_days.add(d)

    for d in free:
        if d not in used and len(used) < cap:
            sessions.append(_session(d, "technique_mur", req.level, req.max_session_min))
            used.add(d)

    if rec_day is None and free:
        unplaced.append("recuperation")
    for cat in unplaced:
        if cat in HARD:
            notes.append(f"« {cat} » non planifié : aucun jour compatible avec une séance intense "
                         "(ajoute un jour libre éloigné du match).")
            continue
        hosts = [x for x in sessions if (x.intensity != "elevee" and x.day_of_week != before) or cat == "recuperation"]
        hosts = [x for x in hosts if sum(1 for y in sessions if y.day_of_week == x.day_of_week) == 1]
        if not hosts:
            notes.append(f"« {cat} » non planifié : plus de place cette semaine.")
            continue
        host = hosts[-1]
        comp = _session(host.day_of_week, cat, req.level, req.max_session_min)
        comp.title = "Complément · " + comp.title
        comp.duration_min = 15 if cat == "recuperation" else 20
        if cat in {"recuperation", "footing"}:
            comp.intensity = "faible"
        sessions.append(comp)
        notes.append(f"« {cat} » ajouté en complément court après la séance du {DAYS[host.day_of_week]}.")

    sessions.sort(key=lambda s: s.day_of_week)
    if len(free) < 2:
        notes.append("Peu de jours disponibles : la progression sera plus lente.")
    return sessions, notes


def generated_program(req: GenerateRequest) -> tuple[Program, list[str]]:
    sessions, notes = generate_week(req)
    return Program(req.name, req.start_date, req.weeks, 5.0, 4, True,
                   f"Généré · niveau {req.level} · focus : {', '.join(req.focus)}", sessions,
                   collective_days=sorted(set(req.collective_days)), match_day=req.match_day), notes

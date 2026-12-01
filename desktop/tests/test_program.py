import sys
from dataclasses import asdict
from datetime import date
from pathlib import Path

import pytest

from footprog_desktop.models.dataset import Dataset
from footprog_desktop.models.program import GenerateRequest, Program, ProgramSession, generate_week, programs_from
from footprog_desktop.services.writer import SupabaseWriter, new_id

CASES = [
    dict(available_days=[0, 2, 4], collective_days=[1, 3], match_day=6, level="intermediaire"),
    dict(available_days=[0, 1, 2, 3, 4, 5], collective_days=[], match_day=None, level="avance"),
    dict(available_days=[2], collective_days=[1, 3], match_day=5, level="debutant", max_session_min=25),
    dict(available_days=[0, 4, 5], collective_days=[2], match_day=6, level="intermediaire", focus=["appuis", "fractionne", "footing"]),
]


@pytest.mark.parametrize("case", CASES)
def test_generator_matches_backend(case):
    """Même résultat que backend/app/services/generator.py (dont le TS est lui-même le port)."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
    pytest.importorskip("pydantic")
    from app.schemas import GenerateRequest as BReq
    from app.services.generator import generate_week as bgen
    req = GenerateRequest(name="t", start_date=date(2026, 12, 7), **case)
    mine, notes = generate_week(req)
    theirs, tnotes = bgen(BReq(**{k: v for k, v in asdict(req).items()}))
    assert notes == tnotes
    def norm(r):
        return {**r, "exercises": [{k: v for k, v in e.items() if v not in (None, "")} for e in r["exercises"]]}
    assert [norm(s.row()) for s in mine] == [norm(t.model_dump()) for t in theirs]


def test_week_plan_progression_and_deload():
    p = Program("p", date(2026, 12, 7), weeks=4, progression_pct=10, deload_every=4,
                sessions=[ProgramSession(0, "footing", "f", 40), ProgramSession(2, "renforcement", "r", 30)])
    plan = p.week_plan()
    assert [w["minutes"] for w in plan] == [70, 80, 85, 55]  # 40/30 → 45/35 → 50/35 → décharge 30/25
    assert plan[3]["deload"] and not plan[2]["deload"]


def test_programs_from_dataset():
    ds = Dataset.from_rows({"programs": [{"id": 1, "name": "A", "start_date": "2026-11-02", "weeks": 6, "progression_pct": 5,
                                          "deload_every": 4, "active": False, "description": ""},
                                         {"id": 2, "name": "B", "start_date": "2026-12-07", "weeks": 4, "progression_pct": 5,
                                          "deload_every": 0, "active": True, "description": ""}],
                            "program_sessions": [{"id": 10, "program_id": 2, "day_of_week": 3, "category": "footing", "title": "x",
                                                  "duration_min": 30, "intensity": "faible", "content": "", "exercises": []},
                                                 {"id": 11, "program_id": 2, "day_of_week": 0, "category": "appuis", "title": "y",
                                                  "duration_min": 30, "intensity": "elevee", "content": "", "exercises": None}]}, "t")
    ps = programs_from(ds)
    assert [p.name for p in ps] == ["B", "A"]  # actif d'abord
    assert [s.day_of_week for s in ps[0].sessions] == [0, 3] and ps[0].sessions[0].exercises == []


def test_new_id_unique_and_safe():
    ids = [new_id() for _ in range(1000)]
    assert len(set(ids)) == 1000 and max(ids) < 2 ** 53


class FakeQuery:
    def __init__(self, log, table):
        self.log, self.table, self.op = log, table, None

    def insert(self, rows):
        self.op = ("insert", rows)
        return self

    def update(self, row):
        self.op = ("update", row)
        return self

    def delete(self):
        self.op = ("delete", None)
        return self

    def eq(self, k, v):
        self.op = (*self.op, ("eq", k, v))
        return self

    def neq(self, k, v):
        self.op = (*self.op, ("neq", k, v))
        return self

    def execute(self):
        self.log.append((self.table, *self.op))


class FakeAuth:
    def __init__(self):
        self.log = []
        outer = self

        class C:
            def table(self, name):
                return FakeQuery(outer.log, name)
        self.client = C()


def test_writer_create_program_deactivates_others():
    a = FakeAuth()
    p = Program("Gen", date(2026, 12, 7), sessions=[ProgramSession(0, "footing", "f", 30)])
    pid = SupabaseWriter(a).create_program(p)
    (t1, op1, row), (t2, op2, rows), (t3, op3, upd, *conds) = a.log
    assert (t1, op1) == ("programs", "insert") and row["id"] == pid and row["start_date"] == "2026-12-07"
    assert (t2, op2) == ("program_sessions", "insert") and rows[0]["program_id"] == pid and "id" in rows[0]
    assert (t3, op3, upd) == ("programs", "update", {"active": False}) and ("neq", "id", pid) in conds


def test_warnings_for_intense_sessions():
    p = Program("p", date(2026, 12, 2), collective_days=[1, 4], match_day=6, sessions=[
        ProgramSession(3, "fractionne", "30/30", 40, "elevee"),   # jeudi, veille du club
        ProgramSession(5, "appuis", "sprints", 30, "elevee"),     # samedi, veille du match
        ProgramSession(0, "recuperation", "récup", 25, "faible")])
    w = p.warnings()
    assert any(x.startswith("Jeudi") and "veille d'un entraînement club" in x for x in w)
    assert any(x.startswith("Samedi") and "veille du match" in x for x in w)
    assert len(w) == 2


def test_generated_program_keeps_schedule():
    from footprog_desktop.models.program import generated_program
    p, _ = generated_program(GenerateRequest("x", date(2026, 12, 2), available_days=[0, 2, 3, 5], collective_days=[4, 1], match_day=6))
    assert p.collective_days == [1, 4] and p.match_day == 6 and p.fields()["collective_days"] == [1, 4]


def test_writer_goals_and_imports():
    from footprog_desktop.models.goal import Goal, Measurement
    a = FakeAuth()
    w = SupabaseWriter(a)
    gid = w.save_goal(Goal("VMA", "manual", 16, unit="km/h", start_date=date(2026, 12, 1)))
    w.add_measurement(gid, Measurement(date(2026, 12, 3), 15.5))
    w.insert_workouts([{"date": "2026-11-20", "category": "footing", "title": "x", "duration_min": 12.0, "external_id": "gpx-1"}])
    w.insert_sleep([])  # rien à envoyer : aucun appel
    (t1, op1, g), (t2, op2, m), (t3, op3, rows) = a.log
    assert (t1, op1) == ("goals", "insert") and g["id"] == gid and g["deadline"] is None and g["start_date"] == "2026-12-01"
    assert (t2, op2) == ("goal_measurements", "insert") and m["goal_id"] == gid and m["date"] == "2026-12-03"
    assert (t3, op3) == ("workouts", "insert") and rows[0]["external_id"] == "gpx-1" and "id" in rows[0]

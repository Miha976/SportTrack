from datetime import date
from pathlib import Path

import pytest

from footprog_desktop.models.dataset import Dataset
from footprog_desktop.models.imports import IMPORTED, MAYBE_DUP, NEW, NIGHT_EXISTS, ActivityItem, SleepItem, classify_activities, classify_sleep
from footprog_desktop.services.importers import _hhmm, parse_activity, parse_sleep_csv

EX = Path(__file__).resolve().parents[2] / "docs" / "exemples"


@pytest.mark.parametrize("name,dist", [("footing.gpx", 2.22), ("seance.tcx", 5.0), ("footing.fit", 6.8)])
def test_parse_examples(name, dist):
    acts = parse_activity(name, (EX / name).read_bytes())
    assert len(acts) == 1 and acts[0]["distance_km"] == dist and acts[0]["external_id"].startswith(name.rsplit(".", 1)[1])
    assert acts[0]["duration_min"] > 0 and acts[0]["avg_hr"]


def test_parse_sleep_csv_and_time_normalisation():
    rows = parse_sleep_csv((EX / "sommeil.csv").read_bytes())
    assert rows[0]["date"] == date(2026, 11, 24) and rows[0]["bedtime"] == "23:15" and rows[0]["kind"] == "night"
    assert _hhmm("7:05") == "07:05" and _hhmm("23h40") == "23:40" and _hhmm("2026-11-24T06:30:00") == "06:30" and _hhmm("25:00") is None
    csv = "jour;durée (min);qualité;type\n29/11/2026;400;9;night\n29/11/2026;30;3;sieste\n".encode()
    r = parse_sleep_csv(csv)
    assert r[0]["date"] == date(2026, 11, 29) and r[0]["quality"] is None and r[1]["kind"] == "nap"


def test_classification():
    ds = Dataset.from_rows({
        "workouts": [{"id": 1, "date": "2026-11-20", "category": "footing", "title": "Footing", "duration_min": 15, "external_id": None},
                     {"id": 2, "date": "2026-11-21", "category": "footing", "title": "", "duration_min": 30, "external_id": "tcx-x-0"}],
        "sleep_entries": [{"id": 3, "date": "2026-11-24", "kind": "night", "duration_min": 400}]}, "t")
    acts = [ActivityItem("a", {"date": date(2026, 11, 20), "duration_min": 12.0, "external_id": "gpx-a"}, "footing", "t"),
            ActivityItem("b", {"date": date(2026, 11, 21), "duration_min": 30.0, "external_id": "tcx-x-0"}, "footing", "t"),
            ActivityItem("c", {"date": date(2026, 11, 22), "duration_min": 39.0, "external_id": "fit-c"}, "footing", "t")]
    classify_activities(acts, ds)
    assert [a.status for a in acts] == [MAYBE_DUP, IMPORTED, NEW] and [a.selected for a in acts] == [False, False, True]
    sleep = [SleepItem({"date": date(2026, 11, 24), "kind": "night"}), SleepItem({"date": date(2026, 11, 24), "kind": "nap"}),
             SleepItem({"date": date(2026, 11, 25), "kind": "night"}), SleepItem({"date": date(2026, 11, 25), "kind": "night"})]
    classify_sleep(sleep, ds)
    assert [s.status for s in sleep] == [NIGHT_EXISTS, NEW, NEW, NIGHT_EXISTS]

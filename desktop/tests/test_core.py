from datetime import date, timedelta
import json

import pytest

from footprog_desktop.models.dataset import Dataset, flatten_backup
from footprog_desktop.services.analytics import overview, fmt_minutes
from footprog_desktop.services.auth import FileStorage
from footprog_desktop.services.sources import BackupFileSource

T = date(2026, 12, 1)


def wk(i, d, dur=60, rpe=5, cat="footing"):
    return {"id": i, "date": d.isoformat(), "category": cat, "title": f"S{i}", "duration_min": dur, "rpe": rpe}


def test_flatten_backup_nests_children():
    state = {"data": {"workouts": [], "sleep": [{"id": 1, "date": "2026-11-30", "duration_min": 400}],
                      "goals": [{"id": 5, "title": "VMA", "measurements": [{"id": 9, "date": "2026-11-01", "value": 15}]}],
                      "programs": [{"id": 2, "name": "P", "sessions": [{"id": 3, "day_of_week": 1}]}],
                      "exercises": [{"id": 1, "is_custom": False}, {"id": 1001, "is_custom": True}]}}
    rows = flatten_backup(state)
    assert rows["goal_measurements"][0]["goal_id"] == 5 and "measurements" not in rows["goals"][0]
    assert rows["program_sessions"][0]["program_id"] == 2
    assert [e["id"] for e in rows["exercises"]] == [1001]
    ds = Dataset.from_rows(rows, "t")
    assert ds["sleep_entries"]["kind"].tolist() == ["night"]  # défaut


def test_acwr_gated_on_history():
    ds = Dataset.from_rows({"workouts": [wk(1, T - timedelta(days=3)), wk(2, T)]}, "t")
    o = overview(ds, T)
    assert o.acwr is None and o.sessions_7d == 2 and o.load_7d == 600


def test_acwr_after_27_days():
    ws = [wk(i, T - timedelta(days=i * 3)) for i in range(10)]  # jusqu'à J-27
    o = overview(Dataset.from_rows({"workouts": ws}, "t"), T)
    # 7 j : J0, J-3, J-6 → 3×300 = 900 ; 28 j : 10×300 = 3000 → chronique 750
    assert o.load_7d == 900 and o.acwr == 1.2


def test_naps_excluded_from_sleep_stats():
    sleep = [{"id": 1, "date": "2026-11-30", "kind": "night", "duration_min": 420, "quality": 3},
             {"id": 2, "date": "2026-11-30", "kind": "nap", "duration_min": 30}]
    o = overview(Dataset.from_rows({"sleep_entries": sleep}, "t"), T)
    assert o.sleep_avg_7d == 420 and o.sleep_debt_7d == 60 and o.last_night["id"] == 1
    assert fmt_minutes(420) == "7 h 00"


def test_backup_source_rejects_other_json(tmp_path):
    f = tmp_path / "x.json"
    f.write_text(json.dumps({"foo": 1}))
    with pytest.raises(ValueError):
        BackupFileSource(f).load()


def test_file_storage_roundtrip(tmp_path):
    s = FileStorage(tmp_path / "d" / "session.json")
    assert s.get_item("k") is None
    s.set_item("k", "v")
    assert FileStorage(s.path).get_item("k") == "v"
    s.remove_item("k")
    assert not s.path.exists()


def test_goal_without_deadline_and_weekly_metrics():
    from footprog_desktop.viewmodels.progress import ProgressViewModel
    ws = [wk(i, T - timedelta(days=i)) for i in range(3)]  # lun 30/11, dim 29/11, sam 28/11 → 2 cette semaine
    goals = [{"id": 1, "title": "3 séances", "metric": "sessions_count", "period": "week", "direction": "increase",
              "target_value": 3, "start_date": "2026-11-01", "status": "active"}]
    vm = ProgressViewModel(today=T)
    vm.set_dataset(Dataset.from_rows({"workouts": ws, "goals": goals}, "t"))
    g = vm.goals()[0]
    assert g.deadline is None and g.current == 2 and g.progress == 66.7
    assert list(vm.weekly_load().sum(axis=1))[-1] == 600  # semaine du 30/11 : 2 × 300


def test_supabase_source_tolerates_missing_table():
    from footprog_desktop.services.sources import SupabaseSource

    class Q:
        def __init__(self, name):
            self.name = name

        def select(self, *_):
            return self

        def order(self, *_):
            return self

        def range(self, *_):
            return self

        def execute(self):
            if self.name == "knowledge_reviews":
                raise Exception("{'code': 'PGRST205', 'message': \"Could not find the table 'public.knowledge_reviews'\"}")

            class R:
                data = []
            return R()

    class A:
        class client:
            @staticmethod
            def table(name):
                return Q(name)

        @staticmethod
        def user_email():
            return "moi@test.fr"

    ds = SupabaseSource(A()).load()
    assert ds.missing_tables == ["knowledge_reviews"] and len(ds["workouts"]) == 0

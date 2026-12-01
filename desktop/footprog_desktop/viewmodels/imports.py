from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, Signal

import re

from ..models.catalog import CATEGORIES
from ..models.dataset import Dataset
from ..models.imports import ActivityItem, ImportBatch, SleepItem, classify_activities, classify_sleep
from ..services.importers import parse_activity, parse_sleep_csv
from ..services.stats import DEFAULT_RPE
from .session import SessionViewModel


def _title(d: dict) -> str:
    """« Running importée (11:00) » → « Footing · montre 11:00 »."""
    m = re.search(r"\((\d{2}:\d{2})\)", d.get("title") or "")
    return f"{CATEGORIES[d['category']][0]} · montre" + (f" {m.group(1)}" if m else "")


class ImportViewModel(QObject):
    changed = Signal()
    done = Signal(str)

    def __init__(self, session: SessionViewModel):
        super().__init__()
        self.session = session
        self.dataset: Dataset | None = None
        self.batch = ImportBatch()

    @property
    def can_write(self) -> bool:
        return self.session.can_write

    def set_dataset(self, ds: Dataset | None) -> None:
        self.dataset = ds
        if ds is not None:  # statuts recalculés (ex. après un import)
            classify_activities(self.batch.activities, ds)
            classify_sleep(self.batch.sleep, ds)
        self.changed.emit()

    def load_files(self, paths: list[str]) -> None:
        b = ImportBatch()
        for p in map(Path, paths):
            try:
                raw = p.read_bytes()
                if p.suffix.lower() == ".csv":
                    b.sleep += [SleepItem(d) for d in parse_sleep_csv(raw)]
                else:
                    for d in parse_activity(p.name, raw):
                        b.activities.append(ActivityItem(p.name, d, d["category"], _title(d), DEFAULT_RPE.get(d["category"])))
            except FileNotFoundError:
                b.errors.append(f"{p.name} : fichier introuvable")
            except Exception as e:  # fichier illisible : on continue avec les autres
                msg = "fichier illisible (XML invalide)" if e.__class__.__name__ == "ParseError" else str(e)
                b.errors.append(f"{p.name} : {msg}")
        b.activities.sort(key=lambda x: x.data["date"])
        b.sleep.sort(key=lambda x: x.data["date"])
        if self.dataset is not None:
            classify_activities(b.activities, self.dataset)
            classify_sleep(b.sleep, self.dataset)
        self.batch = b
        self.changed.emit()

    def clear(self) -> None:
        self.batch = ImportBatch()
        self.changed.emit()

    @property
    def selected_counts(self) -> tuple[int, int]:
        return sum(a.selected for a in self.batch.activities), sum(s.selected for s in self.batch.sleep)

    def commit(self) -> None:
        acts = [a.row() for a in self.batch.activities if a.selected]
        sleep = [s.row() for s in self.batch.sleep if s.selected]
        if not acts and not sleep:
            return

        def run(w):
            return w.insert_workouts(acts), w.insert_sleep(sleep)

        def ok(res):
            n_a, n_s = res
            self.batch = ImportBatch()
            parts = ([f"{n_a} séance{'s' if n_a > 1 else ''}"] if n_a else []) + ([f"{n_s} nuit{'s' if n_s > 1 else ''}/sieste{'s' if n_s > 1 else ''}"] if n_s else [])
            self.done.emit("Importé : " + " et ".join(parts))
        self.session.write(run, ok)

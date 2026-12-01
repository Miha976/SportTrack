from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from ..models.dataset import Dataset
from ..models.goal import Goal, Measurement, goals_from, progress_with
from .session import SessionViewModel

FILTERS = [("En cours", ("active",)), ("Atteints", ("done",)), ("Archivés", ("archived",)), ("Tous", ("active", "done", "archived"))]


class GoalsViewModel(QObject):
    changed = Signal()

    def __init__(self, session: SessionViewModel):
        super().__init__()
        self.session = session
        self.all: list[Goal] = []
        self.filter = 0

    @property
    def can_write(self) -> bool:
        return self.session.can_write

    def set_dataset(self, ds: Dataset | None) -> None:
        self.all = goals_from(ds) if ds is not None else []
        self.changed.emit()

    def set_filter(self, i: int) -> None:
        self.filter = i
        self.changed.emit()

    @property
    def visible(self) -> list[Goal]:
        keep = FILTERS[self.filter][1]
        return [g for g in self.all if g.status in keep]

    def counts(self) -> list[int]:
        return [sum(g.status in keep for g in self.all) for _l, keep in FILTERS]

    # ----- commandes
    def save(self, g: Goal) -> None:
        self.session.write(lambda w: w.save_goal(g))

    def set_status(self, g: Goal, status: str) -> None:
        self.session.write(lambda w: w.set_goal_status(g.id, status))

    def delete(self, g: Goal) -> None:
        self.session.write(lambda w: w.delete_goal(g.id))

    def add_measurement(self, g: Goal, m: Measurement) -> None:
        """Ajoute la mesure ; objectif clos automatiquement s'il est atteint (comme sur le téléphone)."""
        reached = g.status == "active" and progress_with(g, m) >= 100

        def run(w):
            w.add_measurement(g.id, m)
            if reached:
                w.set_goal_status(g.id, "done")
        self.session.write(run)

    def delete_measurement(self, m: Measurement) -> None:
        self.session.write(lambda w: w.delete_measurement(m.id))

from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from ..models.dataset import Dataset
from ..services.analytics import Overview, fmt_minutes, overview


class OverviewViewModel(QObject):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.data: Overview | None = None
        self.dataset: Dataset | None = None

    def set_dataset(self, ds: Dataset | None) -> None:
        self.dataset = ds
        self.data = overview(ds) if ds is not None else None
        self.changed.emit()

    def tiles(self) -> list[tuple[str, str, str, str]]:
        """(module, titre, valeur, détail)"""
        o = self.data
        if o is None:
            return []
        if o.acwr is None:
            acwr = ("—", f"disponible après {27} jours d'historique ({o.history_days} j)")
        else:
            zone = "optimal" if 0.8 <= o.acwr <= 1.3 else ("vigilance" if o.acwr <= 1.5 else "risque") if o.acwr > 1.3 else "sous-charge"
            acwr = (f"{o.acwr:.2f}".replace(".", ","), zone)
        ln = o.last_night
        return [
            ("sessions", "Séances (7 j)", str(o.sessions_7d), f"{o.minutes_7d} min au total"),
            ("load", "Charge sRPE (7 j)", f"{int(o.load_7d)}", "durée × RPE"),
            ("load", "Ratio aigu / chronique", *acwr),
            ("sleep", "Sommeil moyen (7 j)", fmt_minutes(o.sleep_avg_7d), f"dette nette {fmt_minutes(o.sleep_debt_7d)}"),
            ("sleep", "Dernière nuit", fmt_minutes(ln["duration_min"]) if ln else "—",
             f"{ln['date'].strftime('%d/%m')} · qualité {ln['quality'] or '—'}/5" if ln else "aucune nuit saisie"),
        ]

    def recent_workouts(self, n: int = 8) -> list[dict]:
        if self.dataset is None or not len(self.dataset["workouts"]):
            return []
        w = self.dataset["workouts"].sort_values(["date", "id"], ascending=False).head(n)
        return w.to_dict("records")

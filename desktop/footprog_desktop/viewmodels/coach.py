"""ViewModel « Coach · fiches » : relecture des fiches expertes (valider, rejeter, ajuster)."""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from ..config import KNOWLEDGE_DIR
from ..models.dataset import Dataset
from datetime import date

from ..models.knowledge import THEME_LABEL, Fiche, attach_reviews, load_fiches
from ..services.coach_engine import Candidate, compute, reconcile
from .session import SessionViewModel

FILTERS = [("À relire", ("a_valider", "a_revalider")), ("Validées", ("validee",)), ("Rejetées", ("rejetee",)),
           ("Toutes", ("a_valider", "a_revalider", "validee", "rejetee"))]


class CoachViewModel(QObject):
    changed = Signal()
    selection_changed = Signal()
    engine_changed = Signal()

    def __init__(self, session: SessionViewModel, knowledge_dir=KNOWLEDGE_DIR):
        super().__init__()
        self.session = session
        self.dir = knowledge_dir
        self.fiches: list[Fiche] = []
        self.error: str | None = None
        self.filter = 0
        self.selected_id: str | None = None
        self.dataset: Dataset | None = None
        self.today: date | None = None  # fixé par les tests
        self.candidates: list[Candidate] = []
        self.engine_status = ""
        self.engine_error: str | None = None
        self._just_wrote = False

    @property
    def can_write(self) -> bool:
        return self.session.can_write and self.reviews_available

    @property
    def reviews_available(self) -> bool:
        return self.dataset is None or "knowledge_reviews" not in self.dataset.missing_tables

    def set_dataset(self, ds: Dataset | None) -> None:
        self.dataset = ds
        try:
            fiches = load_fiches(self.dir)
            self.error = None if fiches else f"Aucune fiche trouvée dans {self.dir}"
        except Exception as e:  # YAML invalide : on l'affiche plutôt que de planter
            fiches, self.error = [], f"Fiches illisibles : {e}"
        order = list(THEME_LABEL)
        fiches.sort(key=lambda f: order.index(f.theme) if f.theme in order else len(order))
        self.fiches = attach_reviews(fiches, ds)
        if self.selected_id not in [f.id for f in self.visible]:
            self.selected_id = self.visible[0].id if self.visible else None
        self.changed.emit()
        self.run_engine()

    # ----- moteur
    def run_engine(self) -> None:
        """Applique les fiches validées aux données et envoie les suggestions au téléphone (compte connecté).
        Une écriture au plus par chargement : si des écarts persistent juste après, on s'arrête (pas de boucle)."""
        ds = self.dataset
        if ds is None:
            self.candidates, self.engine_status = [], ""
            self.engine_changed.emit()
            return
        try:
            _facts, self.candidates = compute(ds, self.fiches, self.today or date.today())
            self.engine_error = None
        except Exception as e:  # une donnée inattendue ne doit pas casser l'écran
            self.candidates, self.engine_error = [], f"Moteur : {e}"
        validated = sum(f.status == "validee" for f in self.fiches)
        n = len(self.candidates)
        if self.engine_error:
            self.engine_status = self.engine_error
        elif not validated:
            self.engine_status = "Valide des fiches pour que le coach commence à conseiller."
        else:
            self.engine_status = f"{validated} fiche{'s' if validated > 1 else ''} validée{'s' if validated > 1 else ''} · " \
                                 f"{n} suggestion{'s' if n > 1 else ''} aujourd'hui"
        existing = ds["suggestions"].to_dict("records") if len(ds["suggestions"]) else []
        ins, up, de = reconcile(existing, self.candidates)
        pending = bool(ins or up or de)
        if pending and self.session.can_write and not self.engine_error:
            if self._just_wrote:
                self.engine_status += " · écarts persistants, envoi suspendu"
                self._just_wrote = False
            else:
                self._just_wrote = True
                self.engine_status += " · envoi au téléphone…"
                self.session.write(lambda w: w.apply_suggestions(ins, up, de))
        else:
            self._just_wrote = False
            if self.session.can_write and validated and not self.engine_error:
                self.engine_status += " · à jour sur le téléphone"
            elif validated and not self.session.can_write:
                self.engine_status += " · aperçu (hors ligne)"
        self.engine_changed.emit()

    def set_filter(self, i: int) -> None:
        self.filter = i
        if self.selected_id not in [f.id for f in self.visible]:
            self.selected_id = self.visible[0].id if self.visible else None
        self.changed.emit()

    @property
    def visible(self) -> list[Fiche]:
        keep = FILTERS[self.filter][1]
        return [f for f in self.fiches if f.status in keep]

    def counts(self) -> list[int]:
        return [sum(f.status in keep for f in self.fiches) for _l, keep in FILTERS]

    @property
    def progress(self) -> tuple[int, int]:
        return sum(f.status in ("validee", "rejetee") for f in self.fiches), len(self.fiches)

    @property
    def selected(self) -> Fiche | None:
        return next((f for f in self.fiches if f.id == self.selected_id), None)

    def select(self, fiche_id: str | None) -> None:
        if fiche_id != self.selected_id:
            self.selected_id = fiche_id
            self.selection_changed.emit()

    def _next_after(self, fiche_id: str) -> str | None:
        """Après une décision, passe à la fiche suivante à relire."""
        ids = [f.id for f in self.fiches if f.status in ("a_valider", "a_revalider") and f.id != fiche_id]
        later = [i for i in ids if [f.id for f in self.fiches].index(i) > [f.id for f in self.fiches].index(fiche_id)]
        return (later or ids or [fiche_id])[0]

    # ----- commandes
    def decide(self, fiche: Fiche, status: str, note: str = "", overrides: dict | None = None) -> None:
        row = {"fiche_id": fiche.id, "status": status, "fiche_hash": fiche.hash, "note": note.strip(),
               "overrides": {k: v for k, v in (overrides or {}).items() if v not in (None, "", [])}}
        rid = fiche.review.id if fiche.review else None
        nxt = self._next_after(fiche.id) if self.filter == 0 else fiche.id

        def done(_):
            self.selected_id = nxt
        self.session.write(lambda w: w.save_review(rid, row), done)

    def reset(self, fiche: Fiche) -> None:
        if fiche.review:
            self.session.write(lambda w: w.delete_review(fiche.review.id))

"""ViewModel Programme : liste, sélection, génération et édition. Les écritures passent par SessionViewModel.write."""
from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import QObject, Signal

from ..models.dataset import Dataset
from ..models.program import GenerateRequest, Program, ProgramSession, generated_program, programs_from
from .session import SessionViewModel


class ProgramViewModel(QObject):
    changed = Signal()
    selection_changed = Signal()

    def __init__(self, session: SessionViewModel):
        super().__init__()
        self.session = session
        self.programs: list[Program] = []
        self.selected_id: int | None = None

    @property
    def can_write(self) -> bool:
        return self.session.can_write

    def set_dataset(self, ds: Dataset | None) -> None:
        self.programs = programs_from(ds) if ds is not None else []
        ids = [p.id for p in self.programs]
        if self.selected_id not in ids:
            self.selected_id = ids[0] if ids else None
        self.changed.emit()

    @property
    def selected(self) -> Program | None:
        return next((p for p in self.programs if p.id == self.selected_id), None)

    def select(self, program_id: int | None) -> None:
        if program_id != self.selected_id:
            self.selected_id = program_id
            self.selection_changed.emit()

    # ----- commandes
    def preview(self, req: GenerateRequest) -> tuple[Program, list[str]]:
        return generated_program(req)

    def create(self, p: Program) -> None:
        self.session.write(lambda w: w.create_program(p), self._select_after)

    def save_program(self, p: Program) -> None:
        self.session.write(lambda w: w.update_program(p))

    def set_active(self, p: Program, active: bool) -> None:
        self.save_program(replace(p, active=active))

    def delete(self, p: Program) -> None:
        self.session.write(lambda w: w.delete_program(p.id))

    def save_session(self, p: Program, s: ProgramSession) -> None:
        self.session.write(lambda w: w.save_session(p.id, s))

    def delete_session(self, s: ProgramSession) -> None:
        self.session.write(lambda w: w.delete_session(s.id))

    def duplicate(self, p: Program) -> None:
        copy = replace(p, id=None, name=f"{p.name} (copie)", active=False,
                       sessions=[replace(s, id=None) for s in p.sessions])
        self.create(copy)

    def _select_after(self, new_id: int) -> None:
        self.selected_id = new_id

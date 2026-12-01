"""Écritures dans Supabase, avec la session de l'utilisateur (RLS : uniquement ses lignes).
Les identifiants sont générés côté client comme sur le téléphone (horodatage × 100 + aléa), pour que la
synchronisation du mobile retrouve les mêmes lignes."""
from __future__ import annotations

import random
import threading
import time
from typing import Protocol

from ..models.program import Program, ProgramSession
from .auth import AuthService

_lock = threading.Lock()
_last = 0


def new_id() -> int:
    global _last
    with _lock:
        _last = max(_last + 1, int(time.time() * 1000) * 100 + random.randint(0, 99))
        return _last


class Writer(Protocol):
    def create_program(self, p: Program) -> int: ...
    def update_program(self, p: Program) -> None: ...
    def delete_program(self, program_id: int) -> None: ...
    def save_session(self, program_id: int, s: ProgramSession) -> int: ...
    def delete_session(self, session_id: int) -> None: ...


class SupabaseWriter:
    def __init__(self, auth: AuthService):
        self.auth = auth

    def _t(self, name: str):
        return self.auth.client.table(name)

    def _deactivate_others(self, keep: int) -> None:
        self._t("programs").update({"active": False}).eq("active", True).neq("id", keep).execute()

    def create_program(self, p: Program) -> int:
        pid = new_id()
        self._t("programs").insert({"id": pid, **p.fields()}).execute()
        if p.sessions:
            self._t("program_sessions").insert([{"id": new_id(), "program_id": pid, **s.row()} for s in p.sessions]).execute()
        if p.active:
            self._deactivate_others(pid)
        return pid

    def update_program(self, p: Program) -> None:
        self._t("programs").update(p.fields()).eq("id", p.id).execute()
        if p.active:
            self._deactivate_others(p.id)

    def delete_program(self, program_id: int) -> None:
        # séances types supprimées en cascade ; les séances réalisées gardent leur historique (lien remis à vide)
        self._t("programs").delete().eq("id", program_id).execute()

    def save_session(self, program_id: int, s: ProgramSession) -> int:
        if s.id is None:
            sid = new_id()
            self._t("program_sessions").insert({"id": sid, "program_id": program_id, **s.row()}).execute()
            return sid
        self._t("program_sessions").update(s.row()).eq("id", s.id).execute()
        return s.id

    def delete_session(self, session_id: int) -> None:
        self._t("program_sessions").delete().eq("id", session_id).execute()

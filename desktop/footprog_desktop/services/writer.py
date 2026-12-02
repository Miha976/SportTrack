"""Écritures dans Supabase, avec la session de l'utilisateur (RLS : uniquement ses lignes).
Les identifiants sont générés côté client comme sur le téléphone (horodatage × 100 + aléa), pour que la
synchronisation du mobile retrouve les mêmes lignes."""
from __future__ import annotations

import random
import threading
import time
from typing import Protocol

from ..models.goal import Goal, Measurement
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
    def save_goal(self, g: Goal) -> int: ...
    def set_goal_status(self, goal_id: int, status: str) -> None: ...
    def delete_goal(self, goal_id: int) -> None: ...
    def add_measurement(self, goal_id: int, m: Measurement) -> int: ...
    def delete_measurement(self, measurement_id: int) -> None: ...
    def insert_workouts(self, rows: list[dict]) -> int: ...
    def insert_sleep(self, rows: list[dict]) -> int: ...
    def save_review(self, review_id: int | None, row: dict) -> int: ...
    def delete_review(self, review_id: int) -> None: ...
    def apply_suggestions(self, inserts: list[dict], updates: list[dict], deletes: list[int]) -> int: ...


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

    # ----- objectifs
    def save_goal(self, g: Goal) -> int:
        if g.id is None:
            gid = new_id()
            self._t("goals").insert({"id": gid, **g.fields()}).execute()
            return gid
        self._t("goals").update(g.fields()).eq("id", g.id).execute()
        return g.id

    def set_goal_status(self, goal_id: int, status: str) -> None:
        self._t("goals").update({"status": status}).eq("id", goal_id).execute()

    def delete_goal(self, goal_id: int) -> None:
        self._t("goals").delete().eq("id", goal_id).execute()  # mesures supprimées en cascade

    def add_measurement(self, goal_id: int, m: Measurement) -> int:
        mid = new_id()
        self._t("goal_measurements").insert({"id": mid, "goal_id": goal_id, "date": m.date.isoformat(), "value": m.value,
                                             "note": m.note}).execute()
        return mid

    def delete_measurement(self, measurement_id: int) -> None:
        self._t("goal_measurements").delete().eq("id", measurement_id).execute()

    # ----- imports
    def insert_workouts(self, rows: list[dict]) -> int:
        if rows:
            self._t("workouts").insert([{"id": new_id(), **r} for r in rows]).execute()
        return len(rows)

    def insert_sleep(self, rows: list[dict]) -> int:
        if rows:
            self._t("sleep_entries").insert([{"id": new_id(), **r} for r in rows]).execute()
        return len(rows)

    # ----- validation des fiches du moteur
    def save_review(self, review_id: int | None, row: dict) -> int:
        """row : fiche_id, status, fiche_hash, note, overrides."""
        if review_id is None:
            rid = new_id()
            self._t("knowledge_reviews").insert({"id": rid, **row}).execute()
            return rid
        self._t("knowledge_reviews").update(row).eq("id", review_id).execute()
        return review_id

    def delete_review(self, review_id: int) -> None:
        self._t("knowledge_reviews").delete().eq("id", review_id).execute()

    # ----- suggestions du moteur
    def apply_suggestions(self, inserts: list[dict], updates: list[dict], deletes: list[int]) -> int:
        t = "suggestions"
        if inserts:
            self._t(t).insert(inserts).execute()
        for u in updates:
            self._t(t).update({k: v for k, v in u.items() if k != "id"}).eq("id", u["id"]).execute()
        if deletes:
            self._t(t).delete().in_("id", deletes).execute()
        return len(inserts) + len(updates) + len(deletes)

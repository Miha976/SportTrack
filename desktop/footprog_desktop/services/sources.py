"""Sources de données : compte Supabase (avec la session de l'utilisateur → mêmes règles RLS que le mobile)
ou fichier de sauvegarde JSON (hors ligne, démo, tests). Les deux produisent un Dataset."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Protocol

from ..config import TABLES
from ..models.dataset import Dataset, flatten_backup
from .auth import AuthService


class DataSource(Protocol):
    def load(self) -> Dataset: ...


class SupabaseSource:
    PAGE = 1000

    def __init__(self, auth: AuthService):
        self.auth = auth

    def _table(self, name: str) -> list[dict]:
        out: list[dict] = []
        client = self.auth.client
        start = 0
        while True:
            res = client.table(name).select("*").order("id").range(start, start + self.PAGE - 1).execute()
            out.extend(res.data or [])
            if len(res.data or []) < self.PAGE:
                return out
            start += self.PAGE

    def load(self) -> Dataset:
        if not self.auth.user_email():
            raise RuntimeError("Non connecté")
        rows = {t: self._table(t) for t in TABLES}
        rows["exercises"] = [e for e in rows["exercises"] if e.get("is_custom")]  # bibliothèque commune exclue
        return Dataset.from_rows(rows, f"compte {self.auth.user_email()}")


class BackupFileSource:
    def __init__(self, path: str | Path):
        self.path = Path(path)

    def load(self) -> Dataset:
        state = json.loads(self.path.read_text(encoding="utf-8"))
        if "workouts" not in state.get("data", state):
            raise ValueError("Fichier de sauvegarde FootProg invalide")
        return Dataset.from_rows(flatten_backup(state), f"sauvegarde {self.path.name}")

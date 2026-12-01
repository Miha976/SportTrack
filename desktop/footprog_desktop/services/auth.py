"""Compte FootProg : connexion par code reçu par e-mail (comme le mobile), session gardée sur le PC
dans le dossier de l'appli (rafraîchie automatiquement par supabase-py)."""
from __future__ import annotations

import json
import re
import threading
from pathlib import Path

from supabase import Client, ClientOptions, create_client
from supabase_auth import SyncSupportedStorage

from ..config import DATA_DIR, SUPABASE_PUBLISHABLE_KEY, SUPABASE_URL


class FileStorage(SyncSupportedStorage):
    """Stockage de session supabase-py dans un fichier JSON (droits restreints à l'utilisateur)."""

    def __init__(self, path: Path):
        self.path = path
        self._lock = threading.Lock()

    def _read(self) -> dict:
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            return {}

    def get_item(self, key: str) -> str | None:
        return self._read().get(key)

    def set_item(self, key: str, value: str) -> None:
        with self._lock:
            data = self._read()
            data[key] = value
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(data), encoding="utf-8")
            try:
                self.path.chmod(0o600)
            except OSError:
                pass

    def remove_item(self, key: str) -> None:
        with self._lock:
            data = self._read()
            data.pop(key, None)
            if data:
                self.path.write_text(json.dumps(data), encoding="utf-8")
            else:
                self.path.unlink(missing_ok=True)


def _message(e: Exception) -> str:
    m = str(e)
    low = m.lower()
    if "expired" in low or "invalid" in low:
        return "Code invalide ou expiré : redemande un code"
    wait = re.search(r"after (\d+) seconds?", low)
    if wait:  # limite par adresse : un e-mail toutes les 60 s
        return f"Un code vient d'être envoyé : attends {wait.group(1)} s avant d'en redemander un"
    if "rate limit" in low or "429" in m:  # limite du projet : 2 e-mails par heure avec l'envoi intégré de Supabase
        return ("Limite d'envoi d'e-mails atteinte (2 par heure pour tout le projet, téléphone compris). "
                "Si tu as un code reçu il y a moins d’une heure et pas encore utilisé, clique « J’ai déjà un code » ; sinon réessaie plus tard.")
    return m


class AuthService:
    def __init__(self, url: str = SUPABASE_URL, key: str = SUPABASE_PUBLISHABLE_KEY, data_dir: Path = DATA_DIR):
        self.storage = FileStorage(Path(data_dir) / "session.json")
        self.client: Client = create_client(url, key, options=ClientOptions(storage=self.storage, persist_session=True, auto_refresh_token=True, flow_type="implicit"))

    def user_email(self) -> str | None:
        try:
            s = self.client.auth.get_session()  # restaure et rafraîchit la session gardée si besoin
        except Exception:
            return None
        return s.user.email if s and s.user else None

    def send_code(self, email: str) -> None:
        try:
            self.client.auth.sign_in_with_otp({"email": email.strip(), "options": {"should_create_user": True}})
        except Exception as e:
            raise RuntimeError(_message(e)) from e

    def verify_code(self, email: str, code: str) -> str:
        try:
            res = self.client.auth.verify_otp({"email": email.strip(), "token": code.strip(), "type": "email"})
        except Exception as e:
            raise RuntimeError(_message(e)) from e
        if not res.session:
            raise RuntimeError("Connexion refusée")
        return res.user.email if res.user else email

    def sign_out(self) -> None:
        try:
            self.client.auth.sign_out()
        finally:
            self.storage.path.unlink(missing_ok=True)

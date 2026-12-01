"""ViewModel de session : connexion au compte et chargement des données. Les vues n'appellent jamais
directement les services ; elles écoutent les signaux."""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from ..models.dataset import Dataset
from ..services.auth import AuthService
from ..services.sources import BackupFileSource, DataSource, SupabaseSource
from ..services.tasks import run_async
from ..services.writer import SupabaseWriter, Writer


class SessionViewModel(QObject):
    busy_changed = Signal(bool)
    error = Signal(str)
    code_sent = Signal(str)
    signed_in = Signal(str)
    signed_out = Signal()
    data_changed = Signal(object)  # Dataset

    def __init__(self, auth: AuthService | None = None):
        super().__init__()
        self._auth = auth
        self.dataset: Dataset | None = None
        self.source: DataSource | None = None
        self.email: str | None = None
        self.writer_factory = lambda: SupabaseWriter(self.auth)

    @property
    def auth(self) -> AuthService:
        if self._auth is None:
            self._auth = AuthService()
        return self._auth

    # ----- interne
    def _run(self, fn, on_done):
        self.busy_changed.emit(True)

        def done(r):
            self.busy_changed.emit(False)
            on_done(r)

        def fail(m):
            self.busy_changed.emit(False)
            self.error.emit(m)

        run_async(fn, done, fail)

    # ----- commandes
    def restore(self) -> None:
        """Au démarrage : reprend la session gardée sur ce PC, s'il y en a une."""
        self._run(self.auth.user_email, lambda e: self._on_signed_in(e) if e else self.signed_out.emit())

    def send_code(self, email: str) -> None:
        if "@" not in email:
            self.error.emit("Adresse e-mail invalide")
            return
        self._run(lambda: self.auth.send_code(email), lambda _: self.code_sent.emit(email.strip()))

    def verify_code(self, email: str, code: str) -> None:
        if not code.strip().isdigit():
            self.error.emit("Le code ne contient que des chiffres")
            return
        self._run(lambda: self.auth.verify_code(email, code), self._on_signed_in)

    def sign_out(self) -> None:
        def done(_):
            self.email, self.dataset, self.source = None, None, None
            self.signed_out.emit()
        if self.email is None:  # sauvegarde ouverte hors ligne : rien à faire côté compte
            done(None)
        else:
            self._run(self.auth.sign_out, done)

    def open_backup(self, path: str) -> None:
        self.source = BackupFileSource(path)
        self.reload()

    def reload(self) -> None:
        if self.source:
            self._run(self.source.load, self._on_data)

    # ----- écritures (compte uniquement)
    @property
    def can_write(self) -> bool:
        return self.email is not None

    def write(self, fn, on_done=None) -> None:
        """Applique fn(writer) en arrière-plan puis recharge les données."""
        if not self.can_write:
            self.error.emit("Hors ligne : connecte-toi à ton compte pour modifier")
            return
        writer: Writer = self.writer_factory()

        def done(r):
            if on_done:
                on_done(r)
            self.reload()
        self._run(lambda: fn(writer), done)

    def _on_signed_in(self, email: str) -> None:
        self.email = email
        self.source = SupabaseSource(self.auth)
        self.signed_in.emit(email)
        self.reload()

    def _on_data(self, ds: Dataset) -> None:
        self.dataset = ds
        self.data_changed.emit(ds)

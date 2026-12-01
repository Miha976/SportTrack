"""Exécution des appels réseau hors du fil de l'interface (l'appli ne se fige pas)."""
from __future__ import annotations

from typing import Any, Callable

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal


class _Signals(QObject):
    done = Signal(object)
    failed = Signal(str)


class _Task(QRunnable):
    def __init__(self, fn: Callable[[], Any]):
        super().__init__()
        self.fn = fn
        self.signals = _Signals()

    def run(self) -> None:
        try:
            result = self.fn()
        except Exception as e:  # message affiché à l'utilisateur
            self.signals.failed.emit(str(e) or e.__class__.__name__)
        else:
            self.signals.done.emit(result)


_alive: set[_Task] = set()


def run_async(fn: Callable[[], Any], on_done: Callable[[Any], None], on_error: Callable[[str], None]) -> None:
    """Lance fn en arrière-plan ; les rappels s'exécutent dans le fil de l'interface (signaux Qt)."""
    task = _Task(fn)
    _alive.add(task)
    task.signals.done.connect(lambda r: (_alive.discard(task), on_done(r)))
    task.signals.failed.connect(lambda m: (_alive.discard(task), on_error(m)))
    QThreadPool.globalInstance().start(task)

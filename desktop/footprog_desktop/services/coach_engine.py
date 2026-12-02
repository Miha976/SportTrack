"""Accès au moteur (dossier engine/ du dépôt) depuis le client bureau."""
from __future__ import annotations

import sys
from pathlib import Path

_ENGINE = Path(__file__).resolve().parents[3] / "engine"
if str(_ENGINE) not in sys.path:
    sys.path.insert(0, str(_ENGINE))

from footprog_engine import Candidate, compute, reconcile  # noqa: E402

__all__ = ["Candidate", "compute", "reconcile"]

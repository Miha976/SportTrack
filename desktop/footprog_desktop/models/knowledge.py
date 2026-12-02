"""Fiches de la base de connaissances (engine/knowledge/*.yaml) et leur validation personnelle.

Statut effectif d'une fiche pour l'utilisateur :
- « a_valider »   : jamais relue ;
- « validee » / « rejetee » : relue, et le contenu n'a pas changé depuis ;
- « a_revalider » : relue, mais la fiche a été modifiée dans le dépôt depuis (empreinte différente).
Seules les fiches « validee » seront exécutées par le moteur."""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
import yaml

from .dataset import Dataset

STATUS_LABEL = {"a_valider": "À valider", "validee": "Validée", "rejetee": "Rejetée", "a_revalider": "À revalider"}
LEVEL_LABEL = {"A": "Preuve forte", "B": "Preuve modérée", "C": "Preuve limitée"}
THEME_LABEL = {"prevention": "Prévention", "charge": "Charge"}
ACTION_LABEL = {
    "info": "Information", "questionnaire": "Question à poser", "ajouter_echauffement": "Ajouter un échauffement",
    "ajouter_exercice": "Ajouter un exercice", "modifier_seance": "Modifier une séance", "alleger_seance": "Alléger une séance",
    "alleger_semaine": "Alléger la semaine", "decharge": "Décharge", "alerte_consulter": "Alerte / consulter",
}
# Faits que l'appli ne collecte pas (le reste est saisi ou calculable).
MISSING_FACTS: set[str] = set()
# Champs que l'utilisateur peut ajuster pour lui (le moteur les préfère au texte de base).
EDITABLE = ("conditions", "dosage")


@dataclass
class Review:
    id: int
    status: str
    fiche_hash: str
    note: str = ""
    overrides: dict = field(default_factory=dict)


@dataclass
class Fiche:
    data: dict
    file: str
    review: Review | None = None

    @property
    def id(self) -> str:
        return self.data["id"]

    def __getattr__(self, k):  # titre, principe, chiffres… directement
        try:
            return self.__dict__["data"][k]
        except KeyError as e:
            raise AttributeError(k) from e

    @property
    def hash(self) -> str:
        """Empreinte du contenu (hors statut) : change si la fiche est modifiée dans le dépôt."""
        body = {k: v for k, v in self.data.items() if k != "statut"}
        return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]

    @property
    def status(self) -> str:
        if self.review is None:
            return "a_valider"
        return self.review.status if self.review.fiche_hash == self.hash else "a_revalider"

    def effective(self, key: str):
        """Valeur utilisée par le moteur : l'ajustement personnel s'il existe, sinon la fiche."""
        if self.review and key in self.review.overrides:
            return self.review.overrides[key]
        return self.data.get(key)


def load_fiches(directory: Path) -> list[Fiche]:
    out: list[Fiche] = []
    for p in sorted(Path(directory).glob("*.yaml")):
        for d in yaml.safe_load(p.read_text(encoding="utf-8")) or []:
            out.append(Fiche(d, p.name))
    return out


def _clean(v, default=None):
    return default if v is None or (isinstance(v, float) and math.isnan(v)) else v


def attach_reviews(fiches: list[Fiche], ds: Dataset | None) -> list[Fiche]:
    rows = ds["knowledge_reviews"] if ds is not None and "knowledge_reviews" in ds.tables else pd.DataFrame()
    by_id = {r["fiche_id"]: r for r in rows.to_dict("records")} if len(rows) else {}
    for f in fiches:
        r = by_id.get(f.id)
        f.review = Review(int(r["id"]), r["status"], r["fiche_hash"], _clean(r.get("note"), ""), _clean(r.get("overrides"), {}) or {}) if r else None
    return fiches

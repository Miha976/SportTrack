"""Contrôle de la base de connaissances : format complet, identifiants uniques, sources présentes."""
from pathlib import Path

import pytest
import yaml

DIR = Path(__file__).resolve().parents[1] / "knowledge"
ACTIONS = {"info", "questionnaire", "ajouter_echauffement", "ajouter_exercice", "modifier_seance", "alleger_seance",
           "alleger_semaine", "decharge", "alerte_consulter"}
REQUIRED = {"id", "theme", "titre", "principe", "chiffres", "applicable_si", "faits_requis", "conditions", "action",
            "dosage", "contre_indications", "niveau_preuve", "limites", "sources", "statut"}
FICHES = [f for p in sorted(DIR.glob("*.yaml")) for f in yaml.safe_load(p.read_text(encoding="utf-8"))]


def test_ids_uniques():
    ids = [f["id"] for f in FICHES]
    assert len(ids) == len(set(ids)) and len(ids) >= 15


@pytest.mark.parametrize("f", FICHES, ids=lambda f: f["id"])
def test_fiche(f):
    assert REQUIRED <= set(f), REQUIRED - set(f)
    assert f["id"].startswith(f["theme"][:4])
    assert f["action"]["type"] in ACTIONS and f["action"]["detail"]
    assert f["niveau_preuve"] in {"A", "B", "C"}
    assert f["statut"] in {"a_valider", "validee", "rejetee"}
    assert f["sources"] and all(s["ref"] and s["url"].startswith("https://") for s in f["sources"])
    assert f["faits_requis"] and f["conditions"]

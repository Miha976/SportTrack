from datetime import date, datetime, timedelta, timezone

import pytest

from footprog_desktop.config import KNOWLEDGE_DIR
from footprog_desktop.models.dataset import Dataset
from footprog_desktop.models.knowledge import Review, load_fiches
from footprog_engine import compute, reconcile
from footprog_engine.ids import id_from_key

TODAY = date(2026, 12, 2)  # mercredi


def fiches(only=None, overrides=None):
    fs = load_fiches(KNOWLEDGE_DIR)
    for f in fs:
        if only is None or f.id in only:
            f.review = Review(1, "validee", f.hash, "", (overrides or {}).get(f.id, {}))
    return fs


def program(sessions, club=(1, 4), match=6, start="2026-11-30"):
    return {
        "programs": [{"id": 800, "name": "P", "start_date": start, "weeks": 4, "progression_pct": 5, "deload_every": 4, "active": True,
                      "description": "", "collective_days": list(club), "match_day": match}],
        "program_sessions": [{"id": 900 + i, "program_id": 800, "day_of_week": d, "category": c, "title": t, "duration_min": 30,
                              "intensity": it, "content": "", "exercises": [{"name": e} for e in ex]}
                             for i, (d, c, t, it, ex) in enumerate(sessions)],
    }


def ds(**rows):
    return Dataset.from_rows(rows, "t")


def run(d, fs=None, today=TODAY):
    return compute(d, fs or fiches(), today)[1]


def test_ids_identiques_au_telephone():
    # valeurs calculées par idFromKey (suggestions.ts)
    assert id_from_key("engine.prevention_bloc:2026-11-30") == 8885812069952007
    assert id_from_key("load.spike:2026-11-30") == 1143057856964460
    assert id_from_key("é") == 3801482139960368


def test_seules_les_fiches_validees_sont_appliquees():
    assert run(ds(), fiches(only=set())) == []
    c = run(ds(), fiches(only={"prev.antecedents"}))
    assert [x.rule for x in c] == ["engine.prev.antecedents"] and c[0].key == "engine.prev.antecedents:2026-12"


def test_fiche_modifiee_depuis_la_validation_ignoree():
    fs = fiches(only={"prev.antecedents"})
    next(f for f in fs if f.id == "prev.antecedents").review.fiche_hash = "ancienne"
    assert run(ds(), fs) == []


def test_bloc_prevention_regroupe_et_tient_compte_du_programme():
    d = ds(**program([(2, "renforcement", "Renfo", "moderee", ["Nordic hamstring"])]))
    c = run(d, fiches(only={"prev.fifa11plus", "prev.nordic", "prev.copenhague"}))
    assert len(c) == 1 and c[0].title == "Bloc prévention de la semaine" and c[0].key == "engine.prevention:2026-11-30"
    assert set(c[0].fiches) == {"prev.fifa11plus", "prev.copenhague"}  # Nordic déjà au programme


def test_dosage_ajuste_repris():
    c = run(ds(), fiches(only={"prev.copenhague"}, overrides={"prev.copenhague": {"dosage": "1 série de 20 s par côté"}}))
    assert "1 série de 20 s par côté" in c[0].actions[0]


def test_douleur_rouge_et_contre_indication_nordic():
    d = ds(**program([(3, "fractionne", "30/30", "elevee", [])]),
           wellness=[{"id": 1, "date": "2026-12-02", "sleep": 3, "energy": 3, "muscles": 3, "mood": 3,
                      "pains": [{"zone": "ischio", "side": "droite", "intensity": 7, "trend": "pire"}]}])
    c = run(d, fiches(only={"prev.douleur", "prev.nordic", "prev.vitesse"}))
    assert [x.rule for x in c] == ["engine.prev.douleur"]
    assert c[0].priority == "high" and any("30/30 de jeudi" in a for a in c[0].actions) and "l'ischio" not in c[0].title


def test_gene_recurrente_qui_ne_baisse_pas():
    well = [{"id": i, "date": (TODAY - timedelta(days=i)).isoformat(), "sleep": 3, "energy": 3, "muscles": 3, "mood": 3,
             "pains": [{"zone": "mollet", "side": None, "intensity": v, "trend": None}]} for i, v in [(4, 2), (2, 3), (0, 3)]]
    c = run(ds(wellness=well), fiches(only={"prev.problemes_sante"}))
    assert c[0].priority == "high" and "mollet" in c[0].title and "2 → 3/10" in c[0].reason


def test_microcycle_veille_de_match_et_post_match():
    d = ds(**program([(5, "appuis", "Sprints", "elevee", []), (0, "fractionne", "30/30", "elevee", [])], club=(), match=6))
    c = run(d, fiches(only={"charge.microcycle"}), today=date(2026, 12, 3))
    assert "veille du match" in c[0].reason
    c = run(d, fiches(only={"charge.post_match"}), today=date(2026, 12, 7))  # lundi = J+1 du match de dimanche
    assert c and "1 jour après le match" in c[0].reason


def _loads(days_back_load):
    return [{"id": i, "date": (TODAY - timedelta(days=b)).isoformat(), "category": "footing", "title": "", "duration_min": m, "rpe": 5}
            for i, (b, m) in enumerate(days_back_load)]


def test_une_seule_alerte_de_charge():
    # 4 semaines régulières puis une semaine très chargée → hausse brutale ET ratio : une seule suggestion
    hist = [(b, 40) for b in range(7, 35, 2)] + [(b, 120) for b in range(0, 7)]
    c = run(ds(workouts=_loads(hist)), fiches(only={"charge.hausse_brutale", "charge.acwr"}))
    assert len(c) == 1 and c[0].priority == "high"


def test_monotonie():
    c = run(ds(workouts=_loads([(b, 60) for b in range(0, 6)])), fiches(only={"charge.monotonie"}))
    assert c and c[0].rule == "engine.charge.monotonie"


def test_reconcile_respecte_tes_decisions():
    cands = run(ds(), fiches(only={"prev.antecedents", "prev.fifa11plus"}))
    now = datetime(2026, 12, 2, 8, tzinfo=timezone.utc)
    ins, up, de = reconcile([], cands, now)
    assert len(ins) == 2 and all(r["source"] == "engine" and r["status"] == "new" and r["id"] == id_from_key(r["key"]) for r in ins)
    existing = [dict(r) for r in ins]
    existing[0]["status"] = "dismissed"
    existing[1]["title"] = "ancien titre"
    existing.append({"id": 5, "key": "engine.charge.acwr:2026-11-30", "source": "engine", "status": "seen"})
    existing.append({"id": 6, "key": "load.spike:2026-11-30", "source": "local-rules", "status": "new"})
    ins, up, de = reconcile(existing, cands, now)
    assert ins == [] and [u["id"] for u in up] == [existing[1]["id"]] and de == [5]  # ignorée conservée, locale intouchée


def test_reconcile_stable_apres_relecture():
    """Une suggestion relue depuis la base (date au lieu de chaîne) ne doit pas être réécrite à chaque passage."""
    cands = run(ds(), fiches(only={"prev.antecedents"}))
    ins, _, _ = reconcile([], cands)
    back = Dataset.from_rows({"suggestions": ins}, "t")["suggestions"].to_dict("records")
    assert reconcile(back, cands) == ([], [], [])

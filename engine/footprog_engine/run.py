"""Exécution : faits → fiches validées → suggestions, puis écarts avec les suggestions déjà enregistrées."""
from __future__ import annotations

import calendar
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta, timezone

from footprog_desktop.models.dataset import Dataset

from .facts import Facts, compute_facts
from .ids import id_from_key
from .rules import PRIORITY_RANK, RULES, Hit

SOURCE = "engine"
PREVENTION_GROUP_TITLE = "Bloc prévention de la semaine"


@dataclass
class Candidate:
    key: str
    rule: str
    category: str
    priority: str
    title: str
    reason: str
    actions: list[str]
    metrics: dict
    valid_until: str
    fiches: list[str]  # fiches à l'origine de la suggestion

    @property
    def id(self) -> int:
        return id_from_key(self.key)


def _period(hit: Hit, today: date) -> tuple[str, str]:
    """(suffixe de clé, valide jusqu'au)"""
    if hit.period == "day":
        return today.isoformat(), today.isoformat()
    if hit.period == "month":
        last = date(today.year, today.month, calendar.monthrange(today.year, today.month)[1])
        return today.strftime("%Y-%m"), last.isoformat()
    monday = today - timedelta(days=today.weekday())
    return monday.isoformat(), (monday + timedelta(days=6)).isoformat()


def evaluate(fiches, facts: Facts) -> list[tuple[str, Hit]]:
    """Évalue les fiches validées et à jour. `fiches` : objets Fiche (footprog_desktop.models.knowledge)."""
    hits = []
    for f in fiches:
        if f.status != "validee" or f.id not in RULES:
            continue
        data = dict(f.data)
        data["_dosage"] = f.effective("dosage") if (f.review and "dosage" in f.review.overrides) else None
        h = RULES[f.id](facts, data)
        if h is not None:
            hits.append((f.id, h))
    return hits


def resolve(hits: list[tuple[str, Hit]]) -> list[tuple[str, Hit]]:
    """Conflits entre fiches : une seule alerte de charge à la fois (la plus prioritaire)."""
    ids = {i for i, _ in hits}
    if {"charge.hausse_brutale", "charge.acwr"} <= ids:
        h = dict(hits)
        drop = "charge.acwr" if PRIORITY_RANK[h["charge.hausse_brutale"].priority] <= PRIORITY_RANK[h["charge.acwr"].priority] else "charge.hausse_brutale"
        hits = [(i, x) for i, x in hits if i != drop]
    if "charge.sous_charge" in ids and ({"charge.hausse_brutale", "charge.acwr"} & ids):
        hits = [(i, x) for i, x in hits if i != "charge.sous_charge"]
    return hits


def compose(hits: list[tuple[str, Hit]], today: date) -> list[Candidate]:
    out: list[Candidate] = []
    groups: dict[str, list[tuple[str, Hit]]] = {}
    for fid, h in hits:
        if h.group:
            groups.setdefault(h.group, []).append((fid, h))
            continue
        suffix, until = _period(h, today)
        out.append(Candidate(f"engine.{fid}:{suffix}", f"engine.{fid}", h.category, h.priority, h.title, h.reason, h.actions,
                             h.metrics, until, [fid]))
    for g, items in groups.items():
        items.sort(key=lambda x: PRIORITY_RANK[x[1].priority])
        top = items[0][1]
        suffix, until = _period(top, today)
        if len(items) == 1:
            title, reason = top.title, top.reason
        else:
            title = PREVENTION_GROUP_TITLE
            reason = f"{len(items)} exercices de prévention manquent cette semaine : " + ", ".join(h.title for _, h in items) + "."
        actions = [a for _, h in items for a in h.actions]
        out.append(Candidate(f"engine.{g}:{suffix}", f"engine.{g}", top.category, top.priority, title, reason, actions,
                             {"fiches": [fid for fid, _ in items]}, until, [fid for fid, _ in items]))
    out.sort(key=lambda c: (PRIORITY_RANK[c.priority], c.rule))
    return out


def compute(ds: Dataset, fiches, today: date | None = None) -> tuple[Facts, list[Candidate]]:
    today = today or date.today()
    facts = compute_facts(ds, today)
    return facts, compose(resolve(evaluate(fiches, facts)), today)


CONTENT = ("category", "priority", "title", "reason", "actions", "metrics", "valid_until")


def _norm(key: str, v):
    """Comparaison tolérante : dates lues par pandas (date) contre chaînes ISO, valeurs vides."""
    if key == "valid_until" and v is not None and not isinstance(v, str):
        return v.isoformat()[:10] if hasattr(v, "isoformat") else None
    if v is None or (isinstance(v, float) and v != v):
        return None
    return v


def reconcile(existing: list[dict], cands: list[Candidate], now: datetime | None = None):
    """Écarts à appliquer à la table suggestions (seulement celles du moteur).
    - nouvelle clé → insertion (statut « new ») ;
    - clé existante encore ouverte (new / seen) dont le contenu a changé → mise à jour du contenu, statut conservé ;
    - clé ignorée ou acceptée → on n'y touche pas (respect de ta décision) ;
    - suggestion ouverte du moteur dont la condition n'est plus vraie → supprimée."""
    now = (now or datetime.now(timezone.utc)).isoformat().replace("+00:00", "Z")
    mine = {r["key"]: r for r in existing if r.get("source") == SOURCE}
    keys = {c.key for c in cands}
    inserts, updates = [], []
    for c in cands:
        row = {k: v for k, v in asdict(c).items() if k != "fiches"}
        cur = mine.get(c.key)
        if cur is None:
            inserts.append({"id": c.id, **row, "source": SOURCE, "status": "new", "created_at": now, "status_at": None})
        elif cur.get("status") in ("new", "seen") and any(_norm(k, cur.get(k)) != _norm(k, row[k]) for k in CONTENT):
            updates.append({"id": int(cur["id"]), **{k: row[k] for k in CONTENT}})
    deletes = [int(r["id"]) for k, r in mine.items() if k not in keys and r.get("status") in ("new", "seen")]
    return inserts, updates, deletes

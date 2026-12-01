# Contrats de données

Référence commune au client mobile (React), au futur client bureau (Python) et au moteur de suggestions.
Source de vérité côté code : `frontend/src/services/contracts.ts` et `frontend/src/models/types.ts`.

## Repositories

| Interface | Niveau | Méthodes |
|---|---|---|
| `WorkoutRepository` | mobile | `list(q)`, `create`, `update`, `remove` |
| `SleepRepository` | mobile | `list(limit)`, `save(s, id?)`, `remove` |
| `GoalReader` | mobile | `list(status)`, `addMeasurement`, `removeMeasurement` |
| `PlanningReader` | mobile | `planning(start, days)` |
| `TodayReader` | mobile | `dashboard()`, `readiness()` |
| `SuggestionRepository` | mobile | `list({ category, includeClosed })`, `setStatus(id, status)` |
| `GoalAdmin`, `ProgramAdmin`, `AnalyticsReader`, `ExerciseRepository`, `ImportRepository` | bureau | création, édition, analyse, imports — retirés du mobile quand le client Python les reprend |

`MobileDataSource` = le minimum qu'une nouvelle source de données (Supabase) doit implémenter.
`FullDataSource` = mobile + bureau (transition). Les implémentations HTTP (FastAPI) et locale sont vérifiées
à la compilation contre `FullDataSource`.

**Identifiants** : alias `Id` (`number` aujourd'hui). Passage à `string` (uuid) avec Supabase : une ligne
dans `models/types.ts`, le compilateur signale le reste.

## Suggestion

Écrite par le moteur (règles locales aujourd'hui, moteur Python demain), lue par les clients.
Les clients ne modifient que `status` et `status_at`.

| Champ | Type | Rôle |
|---|---|---|
| `id` | Id | identifiant (en local : dérivé de `key`, identique sur tous les appareils) |
| `key` | texte | `règle:période`, ex. `sleep.duration:2026-11-30` (lundi de la semaine) ou `recovery.readiness:2026-12-01` (jour) — **unique** |
| `rule` | texte | règle source, ex. `sleep.duration`, `recovery.readiness`, `load.spike` |
| `source` | `local-rules` \| `engine` | qui l'a produite |
| `category` | `sleep` \| `load` \| `recovery` \| `program` \| `goal` \| `injury` | regroupement |
| `priority` | `high` \| `normal` \| `low` | ordre d'affichage (`low` = positif, non affiché sur « Aujourd'hui ») |
| `title` | texte | titre court |
| `reason` | texte | pourquoi : les chiffres qui l'ont déclenchée |
| `actions` | liste de textes | quoi faire |
| `metrics` | objet `{nom: nombre}` | valeurs chiffrées (graphiques bureau, analyse des réactions) |
| `created_at` | date-heure | création |
| `valid_until` | date | au-delà, non affichée |
| `status` | `new` → `seen` → `accepted` \| `dismissed` | réaction de l'utilisateur |
| `status_at` | date-heure | date de la réaction |

### Règles de réconciliation (à reproduire par le moteur Python)

1. Clé nouvelle → insertion avec `status = new`.
2. Clé existante en `new`/`seen` → contenu mis à jour, statut conservé.
3. Clé existante en `accepted`/`dismissed` → **ne pas toucher** (le choix de l'utilisateur prime ; la règle
   pourra reproposer à la période suivante, nouvelle clé).
4. Suggestion `new`/`seen` dont la règle ne se déclenche plus → supprimée.
5. `accepted`/`dismissed` conservées 120 jours (historique pour affiner le moteur).

### Ébauche de table (Supabase / PostgreSQL)

```sql
create table suggestions (
  id          uuid primary key default gen_random_uuid(),
  user_id     uuid not null references auth.users(id) on delete cascade,
  key         text not null,
  rule        text not null,
  source      text not null check (source in ('local-rules', 'engine')),
  category    text not null check (category in ('sleep','load','recovery','program','goal','injury')),
  priority    text not null check (priority in ('high','normal','low')),
  title       text not null,
  reason      text not null,
  actions     jsonb not null default '[]',
  metrics     jsonb not null default '{}',
  created_at  timestamptz not null default now(),
  valid_until date,
  status      text not null default 'new' check (status in ('new','seen','accepted','dismissed')),
  status_at   timestamptz,
  unique (user_id, key)
);
-- RLS : l'utilisateur lit ses suggestions et ne modifie que status/status_at ;
-- le moteur (service_role) insère et met à jour le reste.
```

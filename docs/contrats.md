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

**Identifiants** : alias `Id` = `number`, stocké en `bigint` dans Supabase. Un appareil peut créer
l'identifiant lui-même (horodatage × 100 + aléa, < 2^53 donc sûr en JavaScript) : c'est ce qui permet de
saisir hors ligne puis de synchroniser. Le moteur et le client bureau laissent la séquence de la base
l'attribuer.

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

### Table

Définie dans `supabase/migrations/20261201150000_initial_schema.sql` (identifiant `bigint`, `user_id`,
clé unique `(user_id, key)`, RLS par utilisateur). Pour l'instant les règles du client mobile écrivent les
suggestions avec la session de l'utilisateur ; quand le moteur Python (clé secrète) prendra le relais, la
politique pourra être resserrée : l'utilisateur ne modifiera plus que `status` et `status_at`.

## Tables Supabase

| Table | Contenu | Correspondance dans l'app |
|---|---|---|
| `workouts` | séances réalisées | `Workout` |
| `sleep_entries` | nuits et siestes (`kind`) — une nuit par jour | `SleepEntry` |
| `goals`, `goal_measurements` | objectifs et mesures | `Goal.measurements` |
| `programs`, `program_sessions` | programmes et séances types | `Program.sessions` |
| `exercises` | bibliothèque commune (lecture seule) + exercices perso | `Exercise` |
| `suggestions` | suggestions du moteur | `Suggestion` |

Chaque table : `user_id` (rempli automatiquement), `created_at`, `updated_at`, RLS « chaque utilisateur
ses lignes ». Correspondance état ↔ tables : `frontend/src/services/local/sync/supabaseMapping.ts`.
Tests du schéma : `supabase/tests/`.

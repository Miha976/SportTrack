// Correspondance état de l'app ↔ tables Supabase (fonctions pures, testées).
// L'état garde des objets imbriqués (mesures dans l'objectif, séances types dans le programme) ;
// la base les range dans des tables séparées. Seules les colonnes listées ici sont échangées :
// user_id, created_at, updated_at sont gérés par la base.
import type { Exercise, Injury, Program, SleepEntry, Suggestion, Wellness } from '../../../models/types'
import type { GoalRec, State, WorkoutRec } from '../db'
import { seedExercises } from '../seed'

export type Row = Record<string, unknown> & { id: number }
export type Tables = Record<TableName, Row[]>

export const COLUMNS = {
  exercises: ['id', 'name', 'category', 'description', 'default_sets', 'default_reps', 'default_duration_s', 'is_custom'],
  goals: ['id', 'title', 'metric', 'category', 'period', 'direction', 'target_value', 'baseline_value', 'unit', 'start_date', 'deadline', 'status'],
  goal_measurements: ['id', 'goal_id', 'date', 'value', 'note'],
  programs: ['id', 'name', 'description', 'start_date', 'weeks', 'progression_pct', 'deload_every', 'active', 'collective_days', 'match_day'],
  program_sessions: ['id', 'program_id', 'day_of_week', 'category', 'title', 'duration_min', 'intensity', 'content', 'exercises'],
  workouts: ['id', 'date', 'category', 'title', 'duration_min', 'distance_km', 'avg_hr', 'max_hr', 'calories', 'rpe', 'notes', 'source', 'external_id', 'program_session_id', 'details', 'exercises_done'],
  sleep_entries: ['id', 'date', 'kind', 'bedtime', 'wake_time', 'duration_min', 'quality', 'deep_min', 'rem_min', 'light_min', 'awake_min', 'awakenings', 'resting_hr', 'hrv_ms', 'source'],
  suggestions: ['id', 'key', 'rule', 'source', 'category', 'priority', 'title', 'reason', 'actions', 'metrics', 'created_at', 'valid_until', 'status', 'status_at'],
  wellness: ['id', 'date', 'sleep', 'energy', 'muscles', 'mood', 'pains', 'note'],
  injuries: ['id', 'zone', 'side', 'date', 'days_out', 'rehab', 'note'],
} as const
export type TableName = keyof typeof COLUMNS

/** Ordre d'écriture : parents avant enfants. Les suppressions se font dans l'ordre inverse. */
export const WRITE_ORDER: TableName[] = ['exercises', 'goals', 'programs', 'goal_measurements', 'program_sessions', 'workouts', 'sleep_entries', 'suggestions', 'wellness', 'injuries']

/** Valeurs par défaut pour les données anciennes (champs ajoutés depuis). */
const DEFAULTS: Partial<Record<TableName, Record<string, unknown>>> = {
  sleep_entries: { kind: 'night', source: 'manuel' },
  workouts: { source: 'manuel', notes: '', title: '', details: {}, exercises_done: [] },
  wellness: { pains: [], note: '' },
  injuries: { note: '', rehab: false },
  goal_measurements: { note: '' },
  program_sessions: { exercises: [], content: '' },
  programs: { description: '', collective_days: [] },
  goals: { unit: '' },
  exercises: { description: '' },
}

const pick = (table: TableName, o: Record<string, unknown>): Row => {
  const r: Record<string, unknown> = {}
  for (const c of COLUMNS[table]) r[c] = o[c] ?? DEFAULTS[table]?.[c] ?? null
  return r as Row
}

/** Horodatage → ISO UTC « …Z » (Postgres renvoie « +00:00 ») pour comparer sans faux écarts. */
const iso = (v: unknown) => (typeof v === 'string' ? new Date(v).toISOString() : v ?? null)

export function stateToTables(s: State): Tables {
  return {
    exercises: s.exercises.filter((e) => e.is_custom).map((e) => pick('exercises', e as never)),
    goals: s.goals.map((g) => pick('goals', g as never)),
    goal_measurements: s.goals.flatMap((g) => g.measurements.map((m) => pick('goal_measurements', { ...m, goal_id: g.id }))),
    programs: s.programs.map((p) => pick('programs', p as never)),
    program_sessions: s.programs.flatMap((p) => p.sessions.map((ps) => pick('program_sessions', { ...ps, program_id: p.id }))),
    workouts: s.workouts.map((w) => pick('workouts', w as never)),
    sleep_entries: s.sleep.map((n) => pick('sleep_entries', n as never)),
    suggestions: (s.suggestions ?? []).map((x) => pick('suggestions', { ...x, created_at: iso(x.created_at), status_at: iso(x.status_at) })),
    wellness: (s.wellness ?? []).map((x) => pick('wellness', x as never)),
    injuries: (s.injuries ?? []).map((x) => pick('injuries', x as never)),
  }
}

export function tablesToState(t: Tables, nextId = 1): State {
  const norm = (table: TableName, rows: Row[]) => rows.map((r) => pick(table, r))
  const measurements = norm('goal_measurements', t.goal_measurements)
  const sessions = norm('program_sessions', t.program_sessions)
  const strip = <T,>(r: Row, key: string) => { const { [key]: _drop, ...rest } = r; void _drop; return rest as T }

  const goals: GoalRec[] = norm('goals', t.goals).map((g) => ({
    ...(g as unknown as GoalRec),
    measurements: measurements.filter((m) => m.goal_id === g.id)
      .sort((a, b) => String(a.date).localeCompare(String(b.date)) || a.id - b.id)
      .map((m) => strip(m, 'goal_id')),
  }))
  const programs: Program[] = norm('programs', t.programs).map((p) => ({
    ...(p as unknown as Program),
    sessions: sessions.filter((ps) => ps.program_id === p.id)
      .sort((a, b) => Number(a.day_of_week) - Number(b.day_of_week) || a.id - b.id)
      .map((ps) => strip(ps, 'program_id')),
  }))
  const custom = norm('exercises', t.exercises.filter((e) => e.is_custom)) as unknown as Exercise[]
  const all = [...t.goals, ...t.goal_measurements, ...t.programs, ...t.program_sessions, ...t.workouts, ...t.sleep_entries, ...t.suggestions, ...t.exercises, ...t.wellness, ...t.injuries]
  return {
    nextId: Math.max(nextId, ...all.map((r) => r.id + 1)),
    exercises: [...seedExercises(), ...custom],
    goals,
    programs,
    workouts: norm('workouts', t.workouts) as unknown as WorkoutRec[],
    sleep: norm('sleep_entries', t.sleep_entries) as unknown as SleepEntry[],
    suggestions: norm('suggestions', t.suggestions).map((x) => ({ ...x, created_at: iso(x.created_at), status_at: iso(x.status_at) })) as unknown as Suggestion[],
    wellness: norm('wellness', t.wellness) as unknown as Wellness[],
    injuries: norm('injuries', t.injuries) as unknown as Injury[],
  }
}

export const isEmptyTables = (t: Tables) => WRITE_ORDER.every((k) => (k === 'exercises' ? !t[k].some((e) => e.is_custom) : !t[k].length))

/** Écarts à appliquer pour passer de `from` (distant) à `to` (voulu), table par table. */
export function diffTables(from: Tables, to: Tables, same: (a: unknown, b: unknown) => boolean) {
  const upserts: Partial<Record<TableName, Row[]>> = {}
  const deletes: Partial<Record<TableName, number[]>> = {}
  for (const t of WRITE_ORDER) {
    const before = new Map(from[t].map((r) => [r.id, r]))
    const after = new Map(to[t].map((r) => [r.id, r]))
    const up = [...after.values()].filter((r) => !before.has(r.id) || !same(before.get(r.id), r))
    const del = [...before.keys()].filter((id) => !after.has(id))
    if (up.length) upserts[t] = up
    if (del.length) deletes[t] = del
  }
  return { upserts, deletes }
}

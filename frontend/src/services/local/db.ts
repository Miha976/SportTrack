// État en mémoire + persistance par seaux. Source de vérité unique du mode sans serveur.
import type { Exercise, Goal, Injury, Program, SleepEntry, Suggestion, Wellness, Workout } from '../../models/types'
import { pickStore, type Bucket, type Store } from './store'

export type GoalRec = Omit<Goal, 'current_value' | 'progress_pct'>
export type WorkoutRec = Omit<Workout, 'load'> & { external_id?: string | null }

export interface State {
  nextId: number
  exercises: Exercise[]
  goals: GoalRec[]
  programs: Program[]
  workouts: WorkoutRec[]
  sleep: SleepEntry[]
  suggestions: Suggestion[]
  wellness: Wellness[]
  injuries: Injury[]
}

export const SCHEMA_VERSION = 1
export const emptyState = (): State => ({ nextId: 1, exercises: [], goals: [], programs: [], workouts: [], sleep: [], suggestions: [], wellness: [], injuries: [] })
const empty = emptyState

let state: State = empty()
let store: Store | null = null
const dirty = new Set<string>()
let flushing: Promise<void> = Promise.resolve()

export const S = () => state
export const snapshot = (): State => JSON.parse(JSON.stringify(state))
export const storeInfo = () => ({ kind: store?.kind ?? 'memory', label: store?.label ?? '' })
/**
 * Identifiant unique entre appareils (synchro) : horodatage × 100 + aléa, toujours croissant.
 * Les anciens petits identifiants restent valides.
 */
export const newId = () => {
  dirty.add('meta')
  const id = Math.max(state.nextId, Date.now() * 100 + Math.floor(Math.random() * 100))
  state.nextId = id + 1
  return id
}

// Notification après chaque écriture locale (utilisée par la synchro).
const listeners = new Set<() => void>()
export const onLocalChange = (fn: () => void) => { listeners.add(fn); return () => listeners.delete(fn) }

/** Valeur annexe stockée à côté des données (ex. dernier état synchronisé). */
export const getExtra = async <T,>(key: string): Promise<T | null> => {
  if (!store) return null
  return ((await store.get(key))?.value as T | undefined) ?? null
}
export const setExtra = async (key: string, value: unknown) => {
  if (store) await store.put(key, { value: JSON.parse(JSON.stringify(value)) })
}
export const removeExtra = async (key: string) => { if (store) await store.remove(key) }

export const monthKey = (prefix: 'workouts' | 'sleep' | 'wellness', date: string) => `${prefix}-${date.slice(0, 7)}`
export const touch = (...keys: string[]) => keys.forEach((k) => dirty.add(k))
export const touchAll = () => {
  ;['meta', 'exercises', 'goals', 'programs', 'suggestions', 'injuries'].forEach((k) => dirty.add(k))
  state.workouts.forEach((w) => dirty.add(monthKey('workouts', w.date)))
  state.sleep.forEach((s) => dirty.add(monthKey('sleep', s.date)))
  state.wellness.forEach((x) => dirty.add(monthKey('wellness', x.date)))
}

function bucketFor(key: string): Bucket | null {
  if (key === 'meta') return { nextId: state.nextId, schema: SCHEMA_VERSION }
  if (key === 'exercises') return { items: state.exercises }
  if (key === 'goals') return { items: state.goals }
  if (key === 'programs') return { items: state.programs }
  if (key === 'suggestions') return { items: state.suggestions }
  if (key === 'injuries') return { items: state.injuries }
  const [prefix, ...rest] = key.split('-')
  const month = rest.join('-')
  const list = prefix === 'workouts' ? state.workouts : prefix === 'sleep' ? state.sleep : prefix === 'wellness' ? state.wellness : null
  if (!list) return null
  const items = (list as { date: string }[]).filter((x) => x.date.startsWith(month))
  return items.length ? { items } : null
}

/** Écrit les seaux modifiés. `silent` : n'avertit pas la synchro (écriture venant d'elle-même). */
export function flush(silent = false): Promise<void> {
  const keys = [...dirty]
  dirty.clear()
  flushing = flushing.catch(() => undefined).then(async () => {
    if (!store) return
    for (const k of keys) {
      const b = bucketFor(k)
      if (b) await store.put(k, JSON.parse(JSON.stringify(b)))
      else await store.remove(k)
    }
    if (keys.length && !silent) listeners.forEach((fn) => fn())
  })
  return flushing
}

function fromBuckets(b: Record<string, Bucket>): State {
  const s = empty()
  const items = <T,>(k: string) => ((b[k]?.items as T[] | undefined) ?? [])
  s.nextId = Number(b.meta?.nextId ?? 1)
  s.exercises = items<Exercise>('exercises')
  s.goals = items<GoalRec>('goals')
  s.programs = items<Program>('programs')
  s.suggestions = items<Suggestion>('suggestions')
  s.injuries = items<Injury>('injuries')
  for (const [k, v] of Object.entries(b)) {
    if (k.startsWith('workouts-')) s.workouts.push(...((v.items as WorkoutRec[]) ?? []))
    if (k.startsWith('sleep-')) s.sleep.push(...((v.items as SleepEntry[]) ?? []))
    if (k.startsWith('wellness-')) s.wellness.push(...((v.items as Wellness[]) ?? []))
  }
  return s
}

export async function initDb(seedExercises: () => Exercise[]) {
  store = await pickStore()
  state = fromBuckets(await store.loadAll())
  if (!state.exercises.length) {
    state.exercises = seedExercises()
    state.nextId = Math.max(state.nextId, ...state.exercises.map((e) => e.id + 1))
    touch('exercises', 'meta')
    await flush()
  }
}

/** Remplace tout (import de sauvegarde, démo, remise à zéro). */
export async function replaceAll(next: State, silent = false) {
  const oldKeys = new Set<string>()
  state.workouts.forEach((w) => oldKeys.add(monthKey('workouts', w.date)))
  state.sleep.forEach((s) => oldKeys.add(monthKey('sleep', s.date)))
  state.wellness.forEach((x) => oldKeys.add(monthKey('wellness', x.date)))
  state = { ...empty(), ...next }
  oldKeys.forEach((k) => dirty.add(k))
  touchAll()
  await flush(silent)
}

export const exportState = () => JSON.stringify({ app: 'footprog', schema: SCHEMA_VERSION, exported_at: new Date().toISOString(), data: state }, null, 1)

export function parseBackup(text: string): State {
  const j = JSON.parse(text)
  const d = j?.data ?? j
  if (!d || !Array.isArray(d.workouts) || !Array.isArray(d.sleep)) throw new Error('Fichier de sauvegarde FootProg invalide')
  return { ...empty(), ...d }
}

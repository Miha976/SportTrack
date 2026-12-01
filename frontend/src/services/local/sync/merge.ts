// Fusion à 3 voies des données entre appareils (fonction pure, testée).
//
// base   = dernier état synchronisé connu de CET appareil
// local  = état actuel de l'appareil
// remote = état actuel du fichier distant (modifié éventuellement par d'autres appareils)
//
// Pour chaque enregistrement (par id) :
//  - modifié d'un seul côté        → on garde ce côté
//  - ajouté d'un côté               → ajouté
//  - supprimé d'un côté, non modifié de l'autre → supprimé
//  - supprimé d'un côté, modifié de l'autre     → on garde la modification (pas de perte)
//  - modifié des deux côtés         → conflit : l'appareil courant l'emporte (signalé)
// Les objets imbriqués (mesures d'un objectif, séances d'un programme) sont fusionnés avec leur parent.
import type { State } from '../db'

type Rec = { id: number }
export const TABLES = ['exercises', 'goals', 'programs', 'workouts', 'sleep', 'suggestions'] as const
export type Table = (typeof TABLES)[number]

/** JSON à clés triées : deux objets égaux donnent la même chaîne quel que soit l'ordre des clés. */
export function canonical(v: unknown): string {
  if (Array.isArray(v)) return `[${v.map(canonical).join(',')}]`
  if (v && typeof v === 'object') {
    const o = v as Record<string, unknown>
    return `{${Object.keys(o).filter((k) => o[k] !== undefined).sort().map((k) => `${JSON.stringify(k)}:${canonical(o[k])}`).join(',')}}`
  }
  return JSON.stringify(v ?? null)
}
export const sameData = (a: unknown, b: unknown) => canonical(a) === canonical(b)

export interface MergeReport {
  fromRemote: number // ajouts / modifs / suppressions venant d'un autre appareil
  fromLocal: number // à envoyer
  conflicts: { table: Table; id: number }[]
}

function mergeTable<T extends Rec>(table: Table, base: T[], local: T[], remote: T[], report: MergeReport): T[] {
  const B = new Map(base.map((r) => [r.id, r]))
  const L = new Map(local.map((r) => [r.id, r]))
  const R = new Map(remote.map((r) => [r.id, r]))
  const ids = new Set<number>([...B.keys(), ...L.keys(), ...R.keys()])
  const out: T[] = []
  for (const id of ids) {
    const b = B.get(id), l = L.get(id), r = R.get(id)
    const lChanged = b === undefined ? l !== undefined : l === undefined || !sameData(l, b)
    const rChanged = b === undefined ? r !== undefined : r === undefined || !sameData(r, b)
    let keep: T | undefined
    if (!lChanged && !rChanged) keep = l
    else if (lChanged && !rChanged) { keep = l; report.fromLocal++ }
    else if (!lChanged && rChanged) { keep = r; report.fromRemote++ }
    else if (l && r && sameData(l, r)) keep = l // même changement des deux côtés
    else if (!l) { keep = r; report.fromRemote++ } // supprimé ici mais modifié ailleurs → on garde
    else if (!r) { keep = l; report.fromLocal++ } // supprimé ailleurs mais modifié ici → on garde
    else { keep = l; report.fromLocal++; report.conflicts.push({ table, id }) }
    if (keep) out.push(keep)
  }
  return out
}

export function merge3(base: State | null, local: State, remote: State): { state: State; report: MergeReport } {
  const report: MergeReport = { fromRemote: 0, fromLocal: 0, conflicts: [] }
  const b = base ?? { nextId: 1, exercises: [], goals: [], programs: [], workouts: [], sleep: [], suggestions: [] }
  const state = { nextId: Math.max(local.nextId, remote.nextId) } as State
  for (const t of TABLES) {
    ;(state as unknown as Record<Table, Rec[]>)[t] = mergeTable(t, (b[t] ?? []) as Rec[], (local[t] ?? []) as Rec[], (remote[t] ?? []) as Rec[], report)
  }
  return { state, report }
}

export const isEmptyState = (s: State) => !s.workouts.length && !s.goals.length && !s.programs.length && !s.sleep.length

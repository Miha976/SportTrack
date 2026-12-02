// Repositories : seul point d'accès aux données pour les ViewModels.
import type {
  Dashboard, Exercise, Id, GenerateRequest, Goal, GoalInput, ImportResult, LoadPoint, PlannedSession, Program,
  ProgramInput, ProgramSession, ProgramSessionInput, Readiness, SleepEntry, SleepInput, WeekStats, Workout,
  WorkoutInput,
} from '../models/types'
import type {
  AnalyticsReader, ExerciseRepository, GoalAdmin, GoalReader, ImportRepository, PlanningReader, ProgramAdmin,
  InjuryRepository, SleepRepository, SuggestionRepository, TodayReader, WellnessRepository, WorkoutRepository,
} from './contracts'
import { http, qs } from './http'

export const goalRepository: GoalReader & GoalAdmin = {
  list: (status?: string) => http.get<Goal[]>(`/goals${qs({ status })}`),
  create: (g: GoalInput) => http.post<Goal>('/goals', g),
  update: (id: Id, g: GoalInput) => http.put<Goal>(`/goals/${id}`, g),
  remove: (id: Id) => http.del(`/goals/${id}`),
  addMeasurement: (id: Id, m: { date: string; value: number; note?: string }) =>
    http.post<Goal>(`/goals/${id}/measurements`, m),
  removeMeasurement: (id: Id, mid: Id) => http.del(`/goals/${id}/measurements/${mid}`),
}

export const programRepository: PlanningReader & ProgramAdmin = {
  list: () => http.get<Program[]>('/programs'),
  planning: (start: string, days = 7) => http.get<PlannedSession[]>(`/programs/planning${qs({ start, days })}`),
  create: (p: ProgramInput) => http.post<Program>('/programs', p),
  update: (id: Id, p: ProgramInput) => http.put<Program>(`/programs/${id}`, p),
  remove: (id: Id) => http.del(`/programs/${id}`),
  generate: (r: GenerateRequest) => http.post<{ program: Program; notes: string[] }>('/programs/generate', r),
  addSession: (pid: Id, s: ProgramSessionInput) => http.post<ProgramSession>(`/programs/${pid}/sessions`, s),
  updateSession: (pid: Id, sid: Id, s: ProgramSessionInput) =>
    http.put<ProgramSession>(`/programs/${pid}/sessions/${sid}`, s),
  removeSession: (pid: Id, sid: Id) => http.del(`/programs/${pid}/sessions/${sid}`),
}

export const workoutRepository: WorkoutRepository = {
  list: (p: { start?: string; end?: string; category?: string; limit?: number } = {}) =>
    http.get<Workout[]>(`/sessions${qs(p)}`),
  create: (w: WorkoutInput) => http.post<Workout>('/sessions', w),
  update: (id: Id, w: WorkoutInput) => http.put<Workout>(`/sessions/${id}`, w),
  remove: (id: Id) => http.del(`/sessions/${id}`),
}

export const sleepRepository: SleepRepository = {
  list: (limit = 60) => http.get<SleepEntry[]>(`/sleep${qs({ limit })}`),
  /** Sans id : crée (une nuit existante à la même date est remplacée). Avec id : modifie cette entrée. */
  save: (s: SleepInput, id?: Id) => (id ? http.put<SleepEntry>(`/sleep/${id}`, s) : http.post<SleepEntry>('/sleep', s)),
  remove: (id: Id) => http.del(`/sleep/${id}`),
}

export const statsRepository: TodayReader & AnalyticsReader = {
  dashboard: () => http.get<Dashboard>('/stats/dashboard'),
  weekly: (weeks = 12) => http.get<WeekStats[]>(`/stats/weekly${qs({ weeks })}`),
  load: (days = 56) => http.get<LoadPoint[]>(`/stats/load${qs({ days })}`),
  readiness: () => http.get<Readiness>('/stats/readiness'),
}

export const exerciseRepository: ExerciseRepository = {
  list: (category?: string) => http.get<Exercise[]>(`/exercises${qs({ category })}`),
}

export const importRepository: ImportRepository = {
  activities: (files: File[]) => {
    const fd = new FormData()
    files.forEach((f) => fd.append('files', f))
    return http.post<ImportResult>('/import/activity', fd)
  },
  sleep: (file: File) => {
    const fd = new FormData()
    fd.append('file', file)
    return http.post<ImportResult>('/import/sleep', fd)
  },
}

/**
 * La version ordinateur (FastAPI) n'a pas de moteur de suggestions : il viendra côté Python
 * (moteur dédié qui écrit dans la table `suggestions`).
 */
export const suggestionRepository: SuggestionRepository = {
  list: async () => [],
  setStatus: async () => { throw new Error('Suggestions indisponibles sur la version serveur locale') },
}

// Bien-être et antécédents : uniquement en mode sans serveur (synchronisé par le compte Supabase).
const noServer = () => { throw new Error('Indisponible sur la version serveur locale') }
export const wellnessRepository: WellnessRepository = {
  get: async () => null,
  list: async () => [],
  save: async () => noServer(),
}
export const injuryRepository: InjuryRepository = {
  list: async () => [],
  save: async () => noServer(),
  remove: async () => noServer(),
}

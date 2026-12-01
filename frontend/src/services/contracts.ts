// Contrats d'accès aux données. Les ViewModels ne dépendent que de ces interfaces.
//
// Deux niveaux :
//  - « mobile »  : ce dont la version téléphone (4 onglets) a besoin. Toute nouvelle source de
//                  données (Supabase) doit au minimum implémenter ces interfaces.
//  - « bureau »  : création, édition, analyse, imports. Utilisé par les écrans masqués en version
//                  allégée ; ces interfaces disparaîtront avec eux quand le client Python les reprendra.
import type {
  Dashboard, Exercise, GenerateRequest, Goal, GoalInput, Id, ImportResult, ISODate, LoadPoint, PlannedSession,
  Program, ProgramInput, ProgramSession, ProgramSessionInput, Readiness, SleepEntry, SleepInput, Suggestion,
  SuggestionCategory, SuggestionStatus, WeekStats, Workout, WorkoutInput,
} from '../models/types'

// ------------------------------------------------------------------ mobile

export interface WorkoutQuery { start?: ISODate; end?: ISODate; category?: string; limit?: number }

export interface WorkoutRepository {
  list(q?: WorkoutQuery): Promise<Workout[]>
  create(w: WorkoutInput): Promise<Workout>
  update(id: Id, w: WorkoutInput): Promise<Workout>
  remove(id: Id): Promise<void>
}

export interface SleepRepository {
  list(limit?: number): Promise<SleepEntry[]>
  /** Sans id : crée (une nuit existante à la même date est remplacée). Avec id : modifie cette entrée. */
  save(s: SleepInput, id?: Id): Promise<SleepEntry>
  remove(id: Id): Promise<void>
}

/** Objectifs côté mobile : consulter et ajouter des mesures. */
export interface GoalReader {
  list(status?: string): Promise<Goal[]>
  addMeasurement(id: Id, m: { date: ISODate; value: number; note?: string }): Promise<Goal>
  removeMeasurement(id: Id, measurementId: Id): Promise<void>
}

/** Séances prévues par le programme actif (lecture). */
export interface PlanningReader {
  planning(start: ISODate, days?: number): Promise<PlannedSession[]>
}

/** Vue « Aujourd'hui » et forme du jour. */
export interface TodayReader {
  dashboard(): Promise<Dashboard>
  readiness(): Promise<Readiness>
}

export interface SuggestionQuery { category?: SuggestionCategory; includeClosed?: boolean }

export interface SuggestionRepository {
  /** Suggestions valides, par priorité. Par défaut : seulement « new » et « seen ». */
  list(q?: SuggestionQuery): Promise<Suggestion[]>
  /** Réaction de l'utilisateur (vue, acceptée, ignorée). */
  setStatus(id: Id, status: SuggestionStatus): Promise<Suggestion>
}

// ------------------------------------------------------------------ bureau (écrans masqués en version allégée)

export interface GoalAdmin {
  create(g: GoalInput): Promise<Goal>
  update(id: Id, g: GoalInput): Promise<Goal>
  remove(id: Id): Promise<void>
}

export interface ProgramAdmin {
  list(): Promise<Program[]>
  create(p: ProgramInput): Promise<Program>
  update(id: Id, p: ProgramInput): Promise<Program>
  remove(id: Id): Promise<void>
  generate(r: GenerateRequest): Promise<{ program: Program; notes: string[] }>
  addSession(programId: Id, s: ProgramSessionInput): Promise<ProgramSession>
  updateSession(programId: Id, sessionId: Id, s: ProgramSessionInput): Promise<ProgramSession>
  removeSession(programId: Id, sessionId: Id): Promise<void>
}

export interface AnalyticsReader {
  weekly(weeks?: number): Promise<WeekStats[]>
  load(days?: number): Promise<LoadPoint[]>
}

export interface ExerciseRepository {
  list(category?: string): Promise<Exercise[]>
}

export interface ImportRepository {
  activities(files: File[]): Promise<ImportResult>
  sleep(file: File): Promise<ImportResult>
}

// ------------------------------------------------------------------ ensemble

/** Ce que toute source de données doit fournir pour la version mobile. */
export interface MobileDataSource {
  workoutRepository: WorkoutRepository
  sleepRepository: SleepRepository
  goalRepository: GoalReader
  programRepository: PlanningReader
  statsRepository: TodayReader
  suggestionRepository: SuggestionRepository
}

/** Version complète (transition) : mobile + écrans bureau. */
export interface FullDataSource extends MobileDataSource {
  goalRepository: GoalReader & GoalAdmin
  programRepository: PlanningReader & ProgramAdmin
  statsRepository: TodayReader & AnalyticsReader
  exerciseRepository: ExerciseRepository
  importRepository: ImportRepository
}

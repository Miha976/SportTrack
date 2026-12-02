// ===== Modèle (M de MVVM) : types du domaine, miroir des schémas de l'API =====

export type Category =
  | 'footing'
  | 'fractionne'
  | 'renforcement'
  | 'appuis'
  | 'technique_mur'
  | 'collectif'
  | 'match'
  | 'recuperation'

export type Metric = 'sessions_count' | 'duration_min' | 'distance_km' | 'sleep_avg_h' | 'manual'
export type Intensity = 'faible' | 'moderee' | 'elevee'
export type Level = 'debutant' | 'intermediaire' | 'avance'
export type ISODate = string
/** Date-heure ISO 8601 (UTC). */
export type ISODateTime = string

/**
 * Identifiant d'un enregistrement. Aujourd'hui un nombre (SQLite, stockage local) ;
 * deviendra `string` (uuid Postgres) avec Supabase : changer ici, le compilateur signalera le reste.
 */
export type Id = number

export interface Exercise {
  id: Id
  name: string
  category: Category
  description: string
  default_sets: number | null
  default_reps: number | null
  default_duration_s: number | null
  is_custom: boolean
}

export interface Measurement {
  id: Id
  date: ISODate
  value: number
  note: string
}

export interface GoalInput {
  title: string
  metric: Metric
  category: Category | null
  period: 'week' | 'total'
  direction: 'increase' | 'decrease'
  target_value: number
  baseline_value: number | null
  unit: string
  start_date: ISODate
  deadline: ISODate | null
  status: 'active' | 'done' | 'archived'
}

export interface Goal extends GoalInput {
  id: Id
  current_value: number | null
  progress_pct: number
  measurements: Measurement[]
}

export interface ProgramExercise {
  name: string
  sets?: number | null
  reps?: number | null
  duration_s?: number | null
  note?: string
}

export interface ProgramSessionInput {
  day_of_week: number
  category: Category
  title: string
  duration_min: number
  intensity: Intensity
  content: string
  exercises: ProgramExercise[]
}

export interface ProgramSession extends ProgramSessionInput {
  id: Id
}

export interface Program {
  id: Id
  name: string
  description: string
  start_date: ISODate
  weeks: number
  progression_pct: number
  deload_every: number
  active: boolean
  /** Calendrier fixe du joueur (affiché dans la semaine type) : entraînements club et jour de match. */
  collective_days?: number[]
  match_day?: number | null
  sessions: ProgramSession[]
}

export type ProgramInput = Omit<Program, 'id' | 'sessions'> & { sessions?: ProgramSessionInput[] }

export interface GenerateRequest {
  name: string
  start_date: ISODate
  weeks: number
  available_days: number[]
  collective_days: number[]
  match_day: number | null
  focus: Category[]
  level: Level
  max_session_min: number
}

export interface PlannedSession {
  date: ISODate
  week_index: number
  deload: boolean
  program_session: ProgramSession
  scaled_duration_min: number
  done_session_id: Id | null
}

export interface WorkoutInput {
  date: ISODate
  category: Category
  title: string
  duration_min: number
  distance_km: number | null
  avg_hr: number | null
  max_hr: number | null
  calories: number | null
  rpe: number | null
  notes: string
  program_session_id: Id | null
  details: Record<string, number | string>
  /** Exercices du modèle cochés comme faits (absent sur les anciennes séances). */
  exercises_done?: string[]
}

export interface Workout extends WorkoutInput {
  id: Id
  source: 'manuel' | 'gpx' | 'tcx' | 'fit'
  load: number
}

export type SleepKind = 'night' | 'nap'

export interface SleepInput {
  date: ISODate
  /** Ancienne donnée sans champ = nuit. */
  kind: SleepKind
  bedtime: string | null
  wake_time: string | null
  duration_min: number
  quality: number | null
  deep_min: number | null
  rem_min: number | null
  light_min: number | null
  awake_min: number | null
  awakenings: number | null
  resting_hr: number | null
  hrv_ms: number | null
}

export interface SleepEntry extends SleepInput {
  id: Id
  source: string
}

export interface ReadinessFactor {
  label: string
  delta: number
}

export type AcwrZone = 'inconnu' | 'sous-charge' | 'optimal' | 'vigilance' | 'risque'

export interface Readiness {
  score: number
  advice: string
  factors: ReadinessFactor[]
  acwr: number | null
  acwr_zone: AcwrZone
}

export interface WeekStats {
  week_start: ISODate
  minutes_by_category: Record<Category, number>
  total_minutes: number
  distance_km: number
  load: number
  sessions: number
  sleep_avg_h: number | null
  footing_pace_min_km: number | null
  planned: number
  planned_done: number
}

export interface LoadPoint {
  date: ISODate
  load: number
  acute: number
  chronic: number
  acwr: number | null
}

export interface Dashboard {
  readiness: Readiness
  this_week: WeekStats
  last_week: WeekStats
  today_plan: PlannedSession[]
  week_plan: PlannedSession[]
  sleep_avg_h_7d: number | null
  streak_days: number
  goals: Goal[]
}

export interface ImportResult {
  imported: number
  skipped: number
  items: string[]
}

// ===== Suggestions =====
// Point de contact entre le moteur de suggestions (règles locales aujourd'hui, moteur Python demain)
// et les clients (mobile React, bureau Python). Aligné sur la future table `suggestions`.

export type SuggestionCategory = 'sleep' | 'load' | 'recovery' | 'program' | 'goal' | 'injury'
export type SuggestionPriority = 'high' | 'normal' | 'low'
/** Cycle de vie : new → seen → accepted | dismissed. La réaction de l'utilisateur sert à affiner le moteur. */
export type SuggestionStatus = 'new' | 'seen' | 'accepted' | 'dismissed'

export interface Suggestion {
  id: Id
  /**
   * Clé stable « règle:période » (ex. `sleep.duration:2026-11-30`) : une même suggestion n'est
   * créée qu'une fois par période, et une suggestion ignorée ne réapparaît pas avant la suivante.
   */
  key: string
  /** Identifiant de la règle qui l'a produite (ex. `sleep.duration`). */
  rule: string
  source: 'local-rules' | 'engine'
  category: SuggestionCategory
  priority: SuggestionPriority
  title: string
  /** Pourquoi cette suggestion : les chiffres qui l'ont déclenchée, en clair. */
  reason: string
  /** Ce qu'il faut faire, concrètement. */
  actions: string[]
  /** Valeurs chiffrées exploitables (graphiques côté bureau, analyse des réactions). */
  metrics: Record<string, number>
  created_at: ISODateTime
  /** Au-delà, la suggestion n'est plus affichée. */
  valid_until: ISODate | null
  status: SuggestionStatus
  status_at: ISODateTime | null
}

// ------------------------------------------------------------------ Bien-être, douleurs, antécédents

export type BodyZone = 'ischio' | 'adducteur' | 'quadriceps' | 'mollet' | 'genou' | 'cheville' | 'hanche' | 'dos' | 'pied' | 'autre'
export type BodySide = 'gauche' | 'droite' | 'deux'
export type PainTrend = 'mieux' | 'pareil' | 'pire'

export interface Pain {
  zone: BodyZone
  side: BodySide | null
  /** 0 à 10 */
  intensity: number
  /** Par rapport à la veille (vide la première fois). */
  trend: PainTrend | null
}

/** Questionnaire du matin : notes de 1 (mauvais) à 5 (très bien). */
export interface WellnessInput {
  date: ISODate
  sleep: number | null
  energy: number | null
  muscles: number | null
  mood: number | null
  pains: Pain[]
  note: string
}
export interface Wellness extends WellnessInput { id: Id }

export interface InjuryInput {
  zone: BodyZone
  side: BodySide | null
  /** Date approximative (le 1er du mois si on ne sait plus le jour). */
  date: ISODate
  days_out: number | null
  rehab: boolean
  note: string
}
export interface Injury extends InjuryInput { id: Id }

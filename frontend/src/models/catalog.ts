// Métadonnées d'affichage : modules (couleur d'accent par écran) et catégories (couleurs de données).
import type { BodySide, BodyZone, Category, Intensity, Metric, PainTrend } from './types'

export type ModuleKey =
  | 'settings'
  | 'dashboard'
  | 'goals'
  | 'program'
  | 'sessions'
  | 'recovery'
  | 'sleep'
  | 'progress'
  | 'watch'

export interface ModuleMeta {
  key: ModuleKey
  label: string
  short: string
  path: string
  color: string
  /** Présent dans le client mobile allégé. */
  lite: boolean
}

/** Une couleur d'accent par module pour se repérer d'un coup d'œil. */
export const MODULES: ModuleMeta[] = [
  { key: 'dashboard', label: 'Tableau de bord', short: 'Accueil', path: '/', color: '#a3e635', lite: true },
  { key: 'goals', label: 'Objectifs', short: 'Objectifs', path: '/objectifs', color: '#fbbf24', lite: true },
  { key: 'program', label: 'Programme', short: 'Plan', path: '/programme', color: '#60a5fa', lite: false },
  { key: 'sessions', label: 'Séances', short: 'Séances', path: '/seances', color: '#fb923c', lite: true },
  { key: 'recovery', label: 'Récupération', short: 'Récup', path: '/recuperation', color: '#34d399', lite: false },
  { key: 'sleep', label: 'Sommeil', short: 'Sommeil', path: '/sommeil', color: '#a78bfa', lite: true },
  { key: 'progress', label: 'Progression', short: 'Stats', path: '/progression', color: '#22d3ee', lite: false },
  { key: 'watch', label: 'Montre & import', short: 'Montre', path: '/montre', color: '#f472b6', lite: false },
  { key: 'settings', label: 'Réglages', short: 'Réglages', path: '/reglages', color: '#94a3b8', lite: true },
]

export const moduleByKey = (k: ModuleKey) => MODULES.find((m) => m.key === k)!

/** Modules affichés dans la navigation selon le mode d'interface. */
export const visibleModules = (lite: boolean, withSettings: boolean) =>
  MODULES.filter((m) => (m.key === 'settings' ? withSettings : !lite || m.lite))
    .map((m) => (lite && m.key === 'dashboard' ? { ...m, label: 'Aujourd’hui', short: 'Aujourd’hui' } : m))

/**
 * Couleurs des catégories (données / graphiques). Ordre fixe validé pour la
 * séparation daltonisme sur fond sombre — ne pas réordonner.
 */
export const CATEGORIES: { key: Category; label: string; color: string; emoji: string }[] = [
  { key: 'footing', label: 'Footing', color: '#338ced', emoji: '🏃' },
  { key: 'fractionne', label: 'Fractionné', color: '#e76624', emoji: '⚡' },
  { key: 'renforcement', label: 'Renforcement', color: '#00a888', emoji: '💪' },
  { key: 'appuis', label: 'Appuis & vitesse', color: '#d28e05', emoji: '🪜' },
  { key: 'technique_mur', label: 'Technique au mur', color: '#e24d8b', emoji: '🧱' },
  { key: 'collectif', label: 'Entraînement club', color: '#0aac23', emoji: '👥' },
  { key: 'match', label: 'Match', color: '#9887ef', emoji: '⚽' },
  { key: 'recuperation', label: 'Récupération', color: '#eb6263', emoji: '🧘' },
]

export const catMeta = (c: Category) => CATEGORIES.find((x) => x.key === c)!

/** Catégories que l'on planifie dans un programme individuel. */
export const PERSONAL_CATEGORIES: Category[] = [
  'footing',
  'fractionne',
  'renforcement',
  'appuis',
  'technique_mur',
  'recuperation',
]

export const INTENSITY_LABEL: Record<Intensity, string> = {
  faible: 'Faible',
  moderee: 'Modérée',
  elevee: 'Élevée',
}

export const DAYS = ['Lundi', 'Mardi', 'Mercredi', 'Jeudi', 'Vendredi', 'Samedi', 'Dimanche']
export const DAYS_SHORT = ['Lun', 'Mar', 'Mer', 'Jeu', 'Ven', 'Sam', 'Dim']

export const METRIC_LABEL: Record<Metric, string> = {
  sessions_count: 'Nombre de séances (auto)',
  duration_min: 'Minutes d’entraînement (auto)',
  distance_km: 'Distance en km (auto)',
  sleep_avg_h: 'Sommeil moyen en h (auto)',
  manual: 'Mesure manuelle (test, record…)',
}

/** RPE : échelle de Borg CR-10 simplifiée. */
export const RPE_LABEL: Record<number, string> = {
  1: 'Très facile',
  2: 'Facile',
  3: 'Modéré',
  4: 'Un peu dur',
  5: 'Dur',
  6: 'Dur +',
  7: 'Très dur',
  8: 'Très dur +',
  9: 'Quasi max',
  10: 'Maximal',
}

// ------------------------------------------------------------------ Bien-être et corps

export const BODY_ZONES: { value: BodyZone; label: string }[] = [
  { value: 'ischio', label: 'Ischio' }, { value: 'adducteur', label: 'Adducteur / aine' }, { value: 'quadriceps', label: 'Quadriceps' },
  { value: 'mollet', label: 'Mollet' }, { value: 'genou', label: 'Genou' }, { value: 'cheville', label: 'Cheville' },
  { value: 'hanche', label: 'Hanche' }, { value: 'dos', label: 'Dos' }, { value: 'pied', label: 'Pied' }, { value: 'autre', label: 'Autre' },
]
export const zoneLabel = (z: string) => BODY_ZONES.find((x) => x.value === z)?.label ?? z
export const SIDES: { value: BodySide; label: string }[] = [
  { value: 'gauche', label: 'Gauche' }, { value: 'droite', label: 'Droite' }, { value: 'deux', label: 'Les deux' },
]
export const TRENDS: { value: PainTrend; label: string }[] = [
  { value: 'mieux', label: 'Mieux' }, { value: 'pareil', label: 'Pareil' }, { value: 'pire', label: 'Moins bien' },
]

/** Les 4 questions du matin (indice de Hooper simplifié), notées de 1 à 5 : 5 = très bien. */
export const WELLNESS_ITEMS = [
  { key: 'sleep', label: 'Sommeil', low: 'très mauvais', high: 'excellent' },
  { key: 'energy', label: 'Énergie', low: 'épuisé', high: 'très frais' },
  { key: 'muscles', label: 'Muscles', low: 'très courbaturé', high: 'aucune courbature' },
  { key: 'mood', label: 'Stress', low: 'très stressé', high: 'détendu' },
] as const
export type WellnessKey = (typeof WELLNESS_ITEMS)[number]['key']

/** Couleur d'une douleur selon la règle des feux tricolores (vert 0–3, orange 4–5, rouge ≥ 6). */
export const painColor = (i: number) => (i >= 6 ? '#dc3c3d' : i >= 4 ? '#fbb315' : '#0aac23')

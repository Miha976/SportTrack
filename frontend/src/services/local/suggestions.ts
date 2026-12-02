// Moteur de suggestions LOCAL (mode sans serveur), en attendant le moteur Python.
// Il produit exactement la forme `Suggestion` que le moteur Python écrira dans la table `suggestions`.
//
// Règles actuelles : conseils sommeil (models/sleepInsights), forme du jour basse, hausse brutale de charge.
// À chaque lecture : les candidats sont recalculés puis réconciliés avec ce qui est stocké :
//  - nouvelle clé                  → créée (statut « new »)
//  - clé existante, new/seen       → contenu mis à jour, statut conservé
//  - clé existante, accepted/dismissed → inchangée (le choix de l'utilisateur est respecté)
//  - new/seen qui n'a plus lieu d'être → retirée ; accepted/dismissed gardées comme historique
import { addDays, mondayOf, todayISO } from '../../models/dates'
import { sleepInsights, type InsightLevel, type SleepInsight } from '../../models/sleepInsights'
import type { Id, Suggestion, SuggestionCategory, SuggestionPriority, Workout } from '../../models/types'
import { flush, S, touch } from './db'
import { readiness } from './stats'

type Candidate = Pick<Suggestion, 'key' | 'rule' | 'category' | 'priority' | 'title' | 'reason' | 'actions' | 'metrics' | 'valid_until'>

const PRIORITY: Record<InsightLevel, SuggestionPriority> = { alert: 'high', tip: 'normal', good: 'low' }
const HISTORY_DAYS = 120

/** Identifiant déterministe dérivé de la clé : deux appareils produisent le même id (pas de doublon à la synchro). */
export function idFromKey(key: string): Id {
  let h1 = 0x811c9dc5, h2 = 0x9e3779b9
  for (let i = 0; i < key.length; i++) {
    const c = key.charCodeAt(i)
    h1 = Math.imul(h1 ^ c, 16777619)
    h2 = Math.imul(h2 ^ c, 2246822519)
  }
  return (h1 >>> 0) * 2 ** 21 + ((h2 >>> 0) & 0x1fffff) // < 2^53
}

const sleepCategory = (i: SleepInsight): SuggestionCategory => (i.id === 'hrv' ? 'recovery' : 'sleep')

function candidates(today: string): Candidate[] {
  const week = mondayOf(today)
  const weekEnd = addDays(week, 6)
  const out: Candidate[] = []
  const s = S()

  // 1. Sommeil (règles transparentes, 14 dernières nuits)
  const insights = sleepInsights(s.sleep, s.workouts as unknown as Workout[])
  for (const i of insights) {
    const rule = `sleep.${i.id}`
    out.push({
      key: `${rule}:${week}`, rule, category: sleepCategory(i), priority: PRIORITY[i.level],
      title: i.title, reason: i.evidence, actions: i.actions, metrics: {}, valid_until: weekEnd,
    })
  }

  // 2. Forme du jour basse → journée récupération
  const r = readiness(today)
  if (r.score < 55) {
    const neg = r.factors.filter((f) => f.delta < 0).map((f) => f.label)
    out.push({
      key: `recovery.readiness:${today}`, rule: 'recovery.readiness', category: 'recovery', priority: 'high',
      title: 'Journée récupération conseillée',
      reason: `Forme du jour ${r.score}/100${neg.length ? ` : ${neg.join(', ')}` : ''}`,
      actions: [r.advice, 'Mobilité, étirements doux ou footing très léger (20-30 min) plutôt qu’une séance intense.', 'Couche-toi à ton heure habituelle, voire 30 min plus tôt.'],
      metrics: { score: r.score }, valid_until: today,
    })
  }

  // 3. Hausse brutale de charge (ratio aiguë/chronique, après 4 semaines d'historique)
  if (r.acwr !== null && (r.acwr_zone === 'risque' || r.acwr_zone === 'vigilance')) {
    const risk = r.acwr_zone === 'risque'
    out.push({
      key: `load.spike:${week}`, rule: 'load.spike', category: 'load', priority: risk ? 'high' : 'normal',
      title: risk ? 'Charge en forte hausse : allège cette semaine' : 'Charge en hausse : surveille la semaine',
      reason: `Ratio charge 7 j / 28 j = ${r.acwr} (repère 0,8 – 1,3)`,
      actions: risk
        ? ['Pas de fractionné ni de sprint cette semaine ; garde technique et récupération.', 'Reviens à une hausse de volume d’environ 10 % par semaine.']
        : ['Évite d’ajouter du volume cette semaine.', 'Garde au moins une journée complète de repos.'],
      metrics: { acwr: r.acwr }, valid_until: weekEnd,
    })
  }
  return out
}

const sameContent = (a: Suggestion, c: Candidate) =>
  a.title === c.title && a.reason === c.reason && a.priority === c.priority && a.valid_until === c.valid_until &&
  JSON.stringify(a.actions) === JSON.stringify(c.actions) && JSON.stringify(a.metrics) === JSON.stringify(c.metrics)

/** Recalcule et réconcilie les suggestions stockées. Écrit seulement s'il y a un changement. */
export async function refreshSuggestions(today = todayISO()) {
  const s = S()
  const now = new Date().toISOString()
  const cands = candidates(today)
  const keys = new Set(cands.map((c) => c.key))
  let changed = false

  for (const c of cands) {
    const cur = s.suggestions.find((x) => x.key === c.key)
    if (!cur) {
      s.suggestions.push({ ...c, id: idFromKey(c.key), source: 'local-rules', created_at: now, status: 'new', status_at: null })
      changed = true
    } else if ((cur.status === 'new' || cur.status === 'seen') && !sameContent(cur, c)) {
      Object.assign(cur, c)
      changed = true
    }
  }
  const minDate = addDays(today, -HISTORY_DAYS)
  // Seules les suggestions de ces règles locales sont retirées ici : celles du moteur (source « engine »)
  // sont gérées par le moteur lui-même.
  const kept = s.suggestions.filter((x) => x.source !== 'local-rules' ? true :
    x.status === 'new' || x.status === 'seen' ? keys.has(x.key) : x.created_at.slice(0, 10) >= minDate)
  if (kept.length !== s.suggestions.length) { s.suggestions = kept; changed = true }

  if (changed) { touch('suggestions'); await flush() }
}

// Bien-être du matin : 4 notes + gênes du jour. Les gênes de la veille sont reprises pour une mise à jour rapide.
import { useEffect, useMemo, useState } from 'react'
import { addDays, todayISO } from '../models/dates'
import type { Pain, Wellness, WellnessInput } from '../models/types'
import { WELLNESS_ITEMS, type WellnessKey } from '../models/catalog'
import { wellnessRepository } from '../services/repositories'
import { useCommand, useResource } from './useResource'

/** Nombre de jours pendant lesquels une gêne non résolue est reprise automatiquement. */
const CARRY_DAYS = 3

export function useWellnessViewModel(onSaved?: () => void) {
  const today = todayISO()
  const res = useResource(async () => {
    const recent = await wellnessRepository.list(CARRY_DAYS + 1)
    return { today: recent.find((w) => w.date === today) ?? null, previous: recent.find((w) => w.date < today && w.date >= addDays(today, -CARRY_DAYS)) ?? null }
  }, [today])
  const cmd = useCommand()
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState<WellnessInput | null>(null)

  const entry: Wellness | null = res.data?.today ?? null
  const carried = useMemo<Pain[]>(() => (res.data?.previous?.pains ?? []).filter((p) => p.intensity > 0).map((p) => ({ ...p, trend: null })), [res.data])

  // Brouillon : l'entrée du jour si elle existe, sinon un questionnaire vide avec les gênes récentes.
  useEffect(() => {
    if (!res.data) return
    const base = res.data.today
    setDraft(base ? { date: base.date, sleep: base.sleep, energy: base.energy, muscles: base.muscles, mood: base.mood, pains: base.pains, note: base.note }
      : { date: today, sleep: null, energy: null, muscles: null, mood: null, pains: carried, note: '' })
  }, [res.data, carried, today])

  const setScore = (k: WellnessKey, v: number) => setDraft((d) => (d ? { ...d, [k]: v } : d))
  const setPain = (i: number, patch: Partial<Pain>) => setDraft((d) => (d ? { ...d, pains: d.pains.map((p, j) => (j === i ? { ...p, ...patch } : p)) } : d))
  const addPain = () => setDraft((d) => (d ? { ...d, pains: [...d.pains, { zone: 'ischio', side: null, intensity: 2, trend: null }] } : d))
  const removePain = (i: number) => setDraft((d) => (d ? { ...d, pains: d.pains.filter((_, j) => j !== i) } : d))

  const complete = !!draft && WELLNESS_ITEMS.every((it) => draft[it.key] !== null)
  const score = (w: Pick<WellnessInput, WellnessKey> | null) => (w ? WELLNESS_ITEMS.reduce((n, it) => n + (w[it.key] ?? 0), 0) : 0)

  const save = () => cmd.run(async () => {
    if (!draft || !complete) return
    // Une gêne remise à 0 est considérée comme terminée : on ne la garde pas.
    await wellnessRepository.save({ ...draft, pains: draft.pains.filter((p) => p.intensity > 0) })
    setEditing(false)
    await res.reload()
    onSaved?.()
  })

  return {
    loading: res.loading, error: res.error ?? cmd.error, busy: cmd.busy,
    entry, draft, editing: editing || (!res.loading && !entry), startEdit: () => setEditing(true), cancel: () => setEditing(false),
    carriedCount: entry ? 0 : carried.length, complete, score,
    setScore, setPain, addPain, removePain, setNote: (note: string) => setDraft((d) => (d ? { ...d, note } : d)), save,
  }
}

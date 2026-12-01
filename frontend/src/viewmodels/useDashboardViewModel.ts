import { useMemo, useState } from 'react'
import { addDays, mondayOf, todayISO } from '../models/dates'
import type { PlannedSession, WorkoutInput } from '../models/types'
import { statsRepository, workoutRepository } from '../services/repositories'
import { defaultRpe } from './workoutDefaults'
import { useCommand, useResource } from './useResource'

export function useDashboardViewModel() {
  const res = useResource(() => statsRepository.dashboard())
  const cmd = useCommand()
  const d = res.data

  const weekDays = useMemo(() => {
    const start = mondayOf(todayISO())
    return Array.from({ length: 7 }, (_, i) => {
      const date = addDays(start, i)
      return { date, isToday: date === todayISO(), planned: d?.week_plan.filter((p) => p.date === date) ?? [] }
    })
  }, [d])

  const [selected, select] = useState<PlannedSession | null>(null)

  /** Enregistre une séance prévue comme faite (valeurs prévues, ajustables via `patch`). */
  const logPlanned = (p: PlannedSession, patch: Partial<WorkoutInput> = {}) =>
    cmd.run(async () => {
      const ps = p.program_session
      await workoutRepository.create({
        date: p.date, category: ps.category, title: ps.title, duration_min: p.scaled_duration_min,
        distance_km: null, avg_hr: null, max_hr: null, calories: null, rpe: defaultRpe(ps.intensity),
        notes: '', program_session_id: ps.id, details: {}, ...patch,
      })
      select(null)
      await res.reload()
    })

  return {
    data: d, reload: res.reload, loading: res.loading, error: res.error ?? cmd.error, busy: cmd.busy,
    weekDays, selected, select, logPlanned,
    markDone: (p: PlannedSession) => logPlanned(p),
  }
}

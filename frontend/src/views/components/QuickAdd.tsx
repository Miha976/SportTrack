// Saisie rapide : ouvre directement le formulaire de l'écran visé.
import { BedDouble, Coffee, Dumbbell, Ruler } from 'lucide-react'
import { useNavigate } from 'react-router-dom'

export type QuickAction = { create: 'workout' } | { create: 'night' | 'nap' } | { create: 'measure' }

export function QuickAdd() {
  const nav = useNavigate()
  const go = (path: string, state: QuickAction) => nav(path, { state })
  return (
    <div className="quick-add">
      <button className="btn" onClick={() => go('/seances', { create: 'workout' })}><Dumbbell size={16} /> Séance</button>
      <button className="btn" onClick={() => go('/sommeil', { create: 'night' })}><BedDouble size={16} /> Nuit</button>
      <button className="btn" onClick={() => go('/sommeil', { create: 'nap' })}><Coffee size={16} /> Sieste</button>
      <button className="btn" onClick={() => go('/objectifs', { create: 'measure' })}><Ruler size={16} /> Mesure</button>
    </div>
  )
}

/** Lit une action de saisie rapide transmise par la navigation, une seule fois. */
export function consumeQuickAction(state: unknown, clear: () => void): QuickAction['create'] | null {
  const c = (state as { create?: QuickAction['create'] } | null)?.create ?? null
  if (c) clear()
  return c
}

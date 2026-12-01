import { useEffect, useState } from 'react'
import type { Suggestion, SuggestionCategory, SuggestionStatus } from '../models/types'
import { suggestionRepository } from '../services/repositories'
import { useCommand, useResource } from './useResource'

/**
 * Suggestions à afficher (filtrées par catégorie / priorité). Les nouvelles passent « vues »
 * à l'affichage ; « Je m'y mets » et « Ignorer » enregistrent la réaction de l'utilisateur.
 * `refreshKey` : change quand les données sources changent (ex. une nuit saisie) → recalcul.
 */
export function useSuggestionsViewModel(opts: { categories?: SuggestionCategory[]; includeLow?: boolean; refreshKey?: unknown } = {}) {
  const res = useResource(() => suggestionRepository.list(), [opts.refreshKey])
  const cmd = useCommand()
  const [hidden, setHidden] = useState<Set<Suggestion['id']>>(new Set())

  const items = (res.data ?? []).filter((s) =>
    !hidden.has(s.id) && (!opts.categories || opts.categories.includes(s.category)) && (opts.includeLow || s.priority !== 'low'))

  // Marque « vues » les nouvelles suggestions affichées (une seule fois).
  const newIds = items.filter((s) => s.status === 'new').map((s) => s.id).join(',')
  useEffect(() => {
    if (!newIds) return
    void Promise.all(items.filter((s) => s.status === 'new').map((s) => suggestionRepository.setStatus(s.id, 'seen'))).catch(() => undefined)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [newIds])

  const react = (s: Suggestion, status: SuggestionStatus) =>
    cmd.run(async () => {
      await suggestionRepository.setStatus(s.id, status)
      setHidden((h) => new Set(h).add(s.id))
    })

  return {
    items, loading: res.loading, error: res.error ?? cmd.error, busy: cmd.busy,
    accept: (s: Suggestion) => react(s, 'accepted'),
    dismiss: (s: Suggestion) => react(s, 'dismissed'),
  }
}

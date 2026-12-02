// Carte « Suggestions » : priorité, raison (chiffres), actions, et réaction de l'utilisateur.
import { Check, ChevronDown, Lightbulb, Siren, Sparkles, X } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import type { Suggestion, SuggestionPriority } from '../../models/types'
import type { useSuggestionsViewModel } from '../../viewmodels/useSuggestionsViewModel'
import { Card, cssVars, ErrorBox } from './ui'

const LEVEL: Record<SuggestionPriority, { label: string; color: string; icon: ReactNode }> = {
  high: { label: 'Priorité', color: '#dc3c3d', icon: <Siren size={16} /> },
  normal: { label: 'Conseil', color: '#fbb315', icon: <Lightbulb size={16} /> },
  low: { label: 'Ça va', color: '#0aac23', icon: <Sparkles size={16} /> },
}

function Item({ s, vm, open, compact }: { s: Suggestion; vm: ReturnType<typeof useSuggestionsViewModel>; open: boolean; compact?: boolean }) {
  const [expanded, setExpanded] = useState(open)
  const l = LEVEL[s.priority]
  return (
    <div className="insight" style={cssVars({ '--c': l.color })}>
      <button className="row insight-head" onClick={() => setExpanded((e) => !e)} aria-expanded={expanded}>
        <span className="insight-icon">{l.icon}</span>
        <b style={{ flex: 1, textAlign: 'left' }}>{s.title}</b>
        {!compact && <span className="tag">{l.label}</span>}
        <ChevronDown size={16} className="faint" style={{ transform: expanded ? 'rotate(180deg)' : undefined, transition: 'transform .15s' }} />
      </button>
      {(!compact || expanded) && <div className="faint" style={{ margin: '6px 0' }}>{s.reason}</div>}
      {expanded && (
        <>
          <ul>{s.actions.map((a) => <li key={a}>{a}</li>)}</ul>
          {s.priority !== 'low' && (
            <div className="row" style={{ gap: 8, marginTop: 10 }}>
              <button className="btn sm" disabled={vm.busy} onClick={() => vm.accept(s)}><Check size={14} /> Je m’y mets</button>
              <button className="btn sm ghost" disabled={vm.busy} onClick={() => vm.dismiss(s)}><X size={14} /> Ignorer</button>
            </div>
          )}
        </>
      )}
    </div>
  )
}

export function SuggestionsCard(props: {
  vm: ReturnType<typeof useSuggestionsViewModel>
  title?: string
  sub?: string
  /** Afficher les actions dépliées (sinon seulement la première suggestion). */
  expandAll?: boolean
  empty?: ReactNode
  footer?: ReactNode
  className?: string
  /** Version courte (téléphone) : une ligne par suggestion, détails au toucher, au plus `limit` visibles. */
  compact?: boolean
  limit?: number
}) {
  const { vm } = props
  const [all, setAll] = useState(false)
  if (!vm.loading && !vm.items.length && !props.empty) return null
  const limit = props.compact ? props.limit ?? 2 : Infinity
  const shown = all ? vm.items : vm.items.slice(0, limit)
  const hidden = vm.items.length - shown.length
  return (
    <Card title={props.title ?? 'Suggestions'} sub={props.compact ? undefined : props.sub} className={props.className}>
      <ErrorBox error={vm.error} />
      <div className="stack">
        {shown.map((s, i) => <Item key={s.id} s={s} vm={vm} compact={props.compact} open={!props.compact && (props.expandAll || i === 0)} />)}
        {!vm.loading && !vm.items.length && props.empty}
      </div>
      {props.compact && (hidden > 0 || all) && vm.items.length > limit && (
        <button className="btn sm ghost mt" onClick={() => setAll((a) => !a)}>
          <ChevronDown size={14} style={{ transform: all ? 'rotate(180deg)' : undefined }} /> {all ? 'Réduire' : `Voir ${hidden} autre${hidden > 1 ? 's' : ''} conseil${hidden > 1 ? 's' : ''}`}
        </button>
      )}
      {props.footer}
    </Card>
  )
}

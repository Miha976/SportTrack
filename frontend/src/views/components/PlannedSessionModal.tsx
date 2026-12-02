// Détail d'une séance prévue + saisie « J'ai fait cette séance » (Programme et Aujourd'hui).
import { Check, Pencil } from 'lucide-react'
import { useState } from 'react'
import { INTENSITY_LABEL, RPE_LABEL } from '../../models/catalog'
import { fmtDate, fmtMinutes } from '../../models/dates'
import type { PlannedSession, ProgramExercise, WorkoutInput } from '../../models/types'
import { defaultRpe } from '../../viewmodels/workoutDefaults'
import { CategoryBadge, cssVars, Field, Modal, NumInput } from './ui'

export const exLine = (e: ProgramExercise) =>
  [e.sets && `${e.sets} séries`, e.reps && `${e.reps} rép.`, e.duration_s && (e.duration_s >= 120 ? `${Math.round(e.duration_s / 60)} min` : `${e.duration_s} s`), e.note].filter(Boolean).join(' · ')

export function PlannedSessionModal(props: {
  p: PlannedSession
  busy: boolean
  onClose: () => void
  onLog: (patch: Partial<WorkoutInput>) => void
  /** Absent en version mobile allégée : la semaine type se modifie sur le client bureau. */
  onEditTemplate?: () => void
}) {
  const { p } = props
  const s = p.program_session
  const [rpe, setRpe] = useState(defaultRpe(s.intensity))
  const [duration, setDuration] = useState<number | null>(p.scaled_duration_min)
  const [notes, setNotes] = useState('')
  // Exercices cochés comme faits (tous par défaut) : le coach s'en sert (Nordic, Copenhague, équilibre…).
  const [done, setDone] = useState<Set<number>>(() => new Set(s.exercises.map((_, i) => i)))
  const toggle = (i: number) => setDone((d) => { const n = new Set(d); if (n.has(i)) n.delete(i); else n.add(i); return n })
  const exercisesDone = () => s.exercises.filter((_, i) => done.has(i)).map((e) => e.name)
  return (
    <Modal title={s.title} onClose={props.onClose} accent="#60a5fa"
      footer={p.done_session_id ? <span className="badge" style={cssVars({ '--c': '#0aac23' })}><Check size={13} /> Séance déjà enregistrée</span> : (
        <>
          {props.onEditTemplate && <button className="btn ghost" onClick={props.onEditTemplate}><Pencil size={14} /> Modifier le modèle</button>}
          <button className="btn primary" disabled={props.busy} onClick={() => props.onLog({ rpe, duration_min: duration ?? p.scaled_duration_min, notes, exercises_done: exercisesDone() })}><Check size={16} /> J'ai fait cette séance</button>
        </>
      )}>
      <div className="row wrap" style={{ gap: 8, marginBottom: 14 }}>
        <CategoryBadge category={s.category} />
        <span className="tag">{fmtDate(p.date, { weekday: 'long', day: 'numeric', month: 'long' })}</span>
        <span className="tag">Semaine {p.week_index}{p.deload ? ' · allégée' : ''}</span>
        <span className="tag">{fmtMinutes(p.scaled_duration_min)} · intensité {INTENSITY_LABEL[s.intensity].toLowerCase()}</span>
      </div>
      {s.content && <p className="muted" style={{ marginTop: 0 }}>{s.content}</p>}
      {s.exercises.length > 0 && !p.done_session_id && (
        <>
          <div className="faint" style={{ marginTop: 6 }}>Décoche ce que tu n'as pas fait :</div>
          <div className="check-list">
            {s.exercises.map((e, i) => (
              <label key={i} className={done.has(i) ? '' : 'off'}>
                <input type="checkbox" checked={done.has(i)} onChange={() => toggle(i)} />
                <span style={{ flex: 1, minWidth: 0 }}><b style={{ fontWeight: 600 }}>{e.name}</b><span className="faint"> {exLine(e) && `· ${exLine(e)}`}</span></span>
              </label>
            ))}
          </div>
        </>
      )}
      {s.exercises.length > 0 && p.done_session_id && (
        <table className="table">
          <thead><tr><th>Exercice</th><th>Volume</th></tr></thead>
          <tbody>{s.exercises.map((e, i) => <tr key={i}><td>{e.name}</td><td className="muted">{exLine(e) || '—'}</td></tr>)}</tbody>
        </table>
      )}
      {!p.done_session_id && (
        <div className="form mt">
          <div className="two">
            <Field label="Durée réelle (min)"><NumInput value={duration} onChange={setDuration} /></Field>
            <Field label={`Ressenti (RPE) : ${rpe} — ${RPE_LABEL[rpe]}`}><input type="range" min={1} max={10} value={rpe} onChange={(e) => setRpe(Number(e.target.value))} /></Field>
          </div>
          <Field label="Notes"><input className="input" value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Sensations, contrôles réussis…" /></Field>
        </div>
      )}
    </Modal>
  )
}

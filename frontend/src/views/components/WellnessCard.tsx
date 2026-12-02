// Carte « Comment ça va ce matin ? » sur Aujourd'hui : 4 notes de 1 à 5 et les gênes du jour.
import { HeartPulse, Pencil, Plus, X } from 'lucide-react'
import { BODY_ZONES, painColor, SIDES, TRENDS, WELLNESS_ITEMS, zoneLabel } from '../../models/catalog'
import type { BodySide, BodyZone, PainTrend } from '../../models/types'
import { useWellnessViewModel } from '../../viewmodels/useWellnessViewModel'
import { Card, cssVars, ErrorBox, Seg } from './ui'

const ACCENT = '#34d399'
const SCORES = [1, 2, 3, 4, 5].map((n) => ({ value: n, label: String(n) }))

export function WellnessCard(props: { onSaved?: () => void; className?: string }) {
  const vm = useWellnessViewModel(props.onSaved)
  const d = vm.draft
  if (vm.loading && !d) return null

  if (!vm.editing && vm.entry) {
    const e = vm.entry
    return (
      <Card className={props.className} style={cssVars({ '--accent': ACCENT })}
        title={<span className="row"><HeartPulse size={16} /> Bien-être du matin · {vm.score(e)}/20</span>}
        action={<button className="btn sm ghost" onClick={vm.startEdit}><Pencil size={14} /> Modifier</button>}>
        <div className="row wrap" style={{ gap: 6 }}>
          {WELLNESS_ITEMS.map((it) => <span key={it.key} className="tag">{it.label} {e[it.key]}/5</span>)}
          {e.pains.map((p, i) => (
            <span key={i} className="badge" style={cssVars({ '--c': painColor(p.intensity) })}>
              {zoneLabel(p.zone)}{p.side ? ` ${p.side === 'deux' ? '(2 côtés)' : p.side}` : ''} · {p.intensity}/10{p.trend ? ` · ${TRENDS.find((t) => t.value === p.trend)?.label.toLowerCase()}` : ''}
            </span>
          ))}
          {!e.pains.length && <span className="faint">Aucune gêne</span>}
        </div>
      </Card>
    )
  }
  if (!d) return null
  return (
    <Card className={props.className} accent style={cssVars({ '--accent': ACCENT })}
      title={<span className="row"><HeartPulse size={16} /> Comment ça va ce matin ?</span>}
      sub="1 = mauvais, 5 = très bien · 10 secondes">
      <ErrorBox error={vm.error} />
      <div className="stack" style={{ gap: 10 }}>
        {WELLNESS_ITEMS.map((it) => (
          <div key={it.key} className="wellness-row">
            <div className="wellness-label"><span>{it.label}</span><span className="faint">{it.low} → {it.high}</span></div>
            <Seg<number> value={d[it.key] ?? 0} options={SCORES} onChange={(v) => vm.setScore(it.key, v)} />
          </div>
        ))}
      </div>

      <div className="stack mt" style={{ gap: 10 }}>
        {vm.carriedCount > 0 && <p className="faint" style={{ margin: 0 }}>Gêne{vm.carriedCount > 1 ? 's' : ''} des derniers jours reprise{vm.carriedCount > 1 ? 's' : ''} : mets à jour l'intensité (0 = disparue).</p>}
        {d.pains.map((p, i) => (
          <div key={i} className="pain-box" style={cssVars({ '--c': painColor(p.intensity) })}>
            <div className="row between">
              <select className="input" aria-label="Zone" value={p.zone} onChange={(e) => vm.setPain(i, { zone: e.target.value as BodyZone })} style={{ maxWidth: 200 }}>
                {BODY_ZONES.map((z) => <option key={z.value} value={z.value}>{z.label}</option>)}
              </select>
              <button className="btn sm ghost" aria-label="Retirer cette gêne" onClick={() => vm.removePain(i)}><X size={14} /></button>
            </div>
            <Seg<BodySide | ''> value={p.side ?? ''} options={SIDES} onChange={(v) => vm.setPain(i, { side: (v || null) as BodySide | null })} />
            <label className="field">
              <span>Intensité : <b style={{ color: 'var(--c)' }}>{p.intensity}/10</b>{p.intensity >= 6 ? ' — arrête les efforts intenses et consulte si ça persiste' : p.intensity >= 4 ? ' — allège tes séances' : ''}</span>
              <input type="range" min={0} max={10} value={p.intensity} onChange={(e) => vm.setPain(i, { intensity: Number(e.target.value) })} />
            </label>
            <div className="row wrap" style={{ gap: 8 }}>
              <span className="faint">Par rapport à hier :</span>
              <Seg<PainTrend | ''> value={p.trend ?? ''} options={TRENDS} onChange={(v) => vm.setPain(i, { trend: (v || null) as PainTrend | null })} />
            </div>
          </div>
        ))}
        <div className="row wrap" style={{ gap: 8 }}>
          <button className="btn sm" onClick={vm.addPain}><Plus size={14} /> {d.pains.length ? 'Autre gêne' : "J'ai une gêne"}</button>
          <span style={{ flex: 1 }} />
          {vm.entry && <button className="btn sm ghost" onClick={vm.cancel}>Annuler</button>}
          <button className="btn sm primary" style={{ background: 'var(--accent)' }} disabled={!vm.complete || vm.busy} onClick={vm.save}>
            {vm.complete ? 'Enregistrer' : 'Réponds aux 4 questions'}
          </button>
        </div>
      </div>
    </Card>
  )
}

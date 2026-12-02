// Antécédents de blessures (Réglages) : le coach s'en sert pour prioriser la prévention.
import { Bandage, Plus, Trash2 } from 'lucide-react'
import { BODY_ZONES, SIDES, zoneLabel } from '../../models/catalog'
import { fmtDate } from '../../models/dates'
import type { BodySide, BodyZone } from '../../models/types'
import { confirmThen } from './confirm'
import { useInjuriesViewModel } from '../../viewmodels/useInjuriesViewModel'
import { Card, ErrorBox, Field, Modal, NumInput, Seg } from './ui'

export function InjuriesCard() {
  const vm = useInjuriesViewModel()
  const f = vm.form?.value
  return (
    <Card title={<span className="row"><Bandage size={16} /> Antécédents de blessures</span>}
      sub="Une blessure passée est le principal facteur de récidive : le coach adapte la prévention à tes zones fragiles."
      action={<button className="btn sm" onClick={vm.openNew}><Plus size={14} /> Ajouter</button>}>
      <ErrorBox error={vm.error} />
      {vm.items.length === 0 ? <p className="faint" style={{ margin: 0 }}>Aucun antécédent renseigné.</p> : (
        <div className="stack" style={{ gap: 6 }}>
          {vm.items.map((i) => (
            <div key={i.id} className="list-item" role="button" tabIndex={0} style={{ cursor: 'pointer' }} onClick={() => vm.openEdit(i)} onKeyDown={(e) => e.key === 'Enter' && vm.openEdit(i)}>
              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ fontWeight: 600 }}>{zoneLabel(i.zone)}{i.side ? ` · ${i.side === 'deux' ? 'les deux côtés' : i.side}` : ''}</div>
                <div className="kpi-inline">
                  <span>{fmtDate(i.date, { month: 'long', year: 'numeric' })}</span>
                  {i.days_out !== null && <span>{i.days_out} j d'arrêt</span>}
                  <span>{i.rehab ? 'rééducation faite' : 'sans rééducation'}</span>
                  {i.note && <span>{i.note}</span>}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
      {vm.form && f && (
        <Modal title={vm.form.id ? 'Modifier l’antécédent' : 'Nouvel antécédent'} onClose={vm.close}
          footer={<>
            {vm.form.id !== undefined && <button className="btn ghost" disabled={vm.busy} onClick={() => confirmThen('Supprimer cet antécédent ?', () => vm.remove(vm.form!.id!))}><Trash2 size={14} /> Supprimer</button>}
            <button className="btn primary" disabled={vm.busy} onClick={vm.save}>Enregistrer</button>
          </>}>
          <div className="form">
            <Field label="Zone">
              <select className="input" value={f.zone} onChange={(e) => vm.update({ zone: e.target.value as BodyZone })}>
                {BODY_ZONES.map((z) => <option key={z.value} value={z.value}>{z.label}</option>)}
              </select>
            </Field>
            {/* div et non label : un clic sur l'intitulé ne doit pas activer le premier bouton */}
            <div className="field"><span>Côté</span><Seg<BodySide | ''> value={f.side ?? ''} options={SIDES} onChange={(v) => vm.update({ side: (v || null) as BodySide | null })} /></div>
            <div className="two">
              <Field label="Mois (approximatif)">
                <input className="input" type="month" value={f.date.slice(0, 7)} onChange={(e) => e.target.value && vm.update({ date: `${e.target.value}-01` })} />
              </Field>
              <Field label="Jours d'arrêt"><NumInput value={f.days_out} min={0} onChange={(v) => vm.update({ days_out: v === null ? null : Math.max(0, Math.round(v)) })} /></Field>
            </div>
            <div className="field"><span>Rééducation avec un kiné</span>
              <Seg<'oui' | 'non'> value={f.rehab ? 'oui' : 'non'} options={[{ value: 'oui', label: 'Oui' }, { value: 'non', label: 'Non' }]} onChange={(v) => vm.update({ rehab: v === 'oui' })} />
            </div>
            <Field label="Note"><input className="input" value={f.note} onChange={(e) => vm.update({ note: e.target.value })} placeholder="Claquage, entorse, contracture…" /></Field>
          </div>
        </Modal>
      )}
    </Card>
  )
}

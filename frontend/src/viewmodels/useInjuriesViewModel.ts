import { useState } from 'react'
import { todayISO } from '../models/dates'
import type { Injury, InjuryInput } from '../models/types'
import { injuryRepository } from '../services/repositories'
import { useCommand, useResource } from './useResource'

const blank = (): InjuryInput => ({ zone: 'ischio', side: null, date: `${todayISO().slice(0, 7)}-01`, days_out: null, rehab: false, note: '' })

export function useInjuriesViewModel() {
  const res = useResource(() => injuryRepository.list())
  const cmd = useCommand()
  const [form, setForm] = useState<{ id?: number; value: InjuryInput } | null>(null)
  return {
    items: res.data ?? [], loading: res.loading, error: res.error ?? cmd.error, busy: cmd.busy,
    form, openNew: () => setForm({ value: blank() }),
    openEdit: (i: Injury) => { const { id, ...value } = i; setForm({ id, value }) },
    close: () => setForm(null),
    update: (patch: Partial<InjuryInput>) => setForm((f) => (f ? { ...f, value: { ...f.value, ...patch } } : f)),
    save: () => cmd.run(async () => { if (!form) return; await injuryRepository.save(form.value, form.id); setForm(null); await res.reload() }),
    remove: (id: number) => cmd.run(async () => { await injuryRepository.remove(id); setForm(null); await res.reload() }),
  }
}

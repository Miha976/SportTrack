import { useState, useSyncExternalStore } from 'react'
import { IS_LOCAL } from '../services/repositories'
import { saveTextFile } from '../services/local/download'
import {
  connectGithub, disconnectGithub, getSyncConfig, replacedBackupJson, resolveFirstSync, syncAvailable, syncNow, syncStatus,
} from '../services/local/sync/syncEngine'
import { confirmDialog } from '../views/components/confirm'
import { useCommand } from './useResource'

/** État de synchro partagé (indicateur, rechargement des écrans). */
export const useSyncStatus = () => useSyncExternalStore(syncStatus.subscribe, syncStatus.get)

export function useSyncViewModel() {
  const status = useSyncStatus()
  const cmd = useCommand()
  const cfg = getSyncConfig()
  const [form, setForm] = useState({ owner: cfg?.owner ?? '', repo: cfg?.repo ?? 'SportTrack-data', path: cfg?.path ?? 'data.json', token: '' })

  return {
    available: IS_LOCAL && syncAvailable(),
    status, config: cfg, form, busy: cmd.busy || status.state === 'syncing', error: cmd.error,
    update: (patch: Partial<typeof form>) => setForm((f) => ({ ...f, ...patch })),
    connect: () =>
      cmd.run(async () => {
        if (!form.owner.trim() || !form.repo.trim() || !form.token.trim()) throw new Error('Renseigne le compte, le dépôt et le jeton')
        await connectGithub(form)
        setForm((f) => ({ ...f, token: '' }))
      }),
    syncNow: () => cmd.run(syncNow),
    disconnect: () =>
      cmd.run(async () => {
        if (await confirmDialog('Arrêter la synchro sur cet appareil ? Les données restent ici et sur GitHub ; le jeton est oublié.', false)) await disconnectGithub()
      }),
    keepRemote: () =>
      cmd.run(async () => {
        if (await confirmDialog('Remplacer les données de cet appareil par celles de GitHub ? (Une copie de celles de l’appareil est gardée, récupérable ici.)')) await resolveFirstSync('remote')
      }),
    keepLocal: () =>
      cmd.run(async () => {
        if (await confirmDialog('Remplacer les données sur GitHub par celles de cet appareil ? (Une copie de celles de GitHub est gardée, récupérable ici.)')) await resolveFirstSync('local')
      }),
    downloadReplaced: () =>
      cmd.run(async () => {
        const json = await replacedBackupJson()
        if (json) await saveTextFile('footprog-donnees-remplacees.json', json)
      }),
  }
}

export function syncLabel(s: ReturnType<typeof syncStatus.get>): { text: string; color: string } {
  const ago = (t: number) => {
    const m = Math.round((Date.now() - t) / 60000)
    return m < 1 ? 'à l’instant' : m < 60 ? `il y a ${m} min` : `il y a ${Math.round(m / 60)} h`
  }
  switch (s.state) {
    case 'syncing': return { text: 'Synchronisation…', color: '#338ced' }
    case 'idle': return { text: s.lastSync ? `Synchronisé ${ago(s.lastSync)}` : 'Synchro prête', color: '#0aac23' }
    case 'offline': return { text: 'Hors ligne · synchro au retour du réseau', color: '#d28e05' }
    case 'error': return { text: `Erreur de synchro : ${s.message}`, color: '#dc3c3d' }
    case 'needs-choice': return { text: 'Synchro en attente de ton choix', color: '#d28e05' }
    case 'off': return { text: 'Données sur cet appareil uniquement', color: '#6b778c' }
    default: return { text: 'Données sur cet appareil uniquement', color: '#6b778c' }
  }
}

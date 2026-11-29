// Synchronisation entre appareils via un fichier JSON dans un dépôt GitHub privé.
//
// Quand ? au démarrage, ~4 s après chaque modification locale, au retour du réseau,
// quand l'app revient au premier plan, et toutes les 2 min tant qu'elle est ouverte.
// Comment ? lecture du fichier (sha) → fusion à 3 voies (base = dernier état synchronisé)
// → écriture conditionnelle au sha (si un autre appareil a écrit entre-temps : on recommence).
import { SCHEMA_VERSION, getExtra, onLocalChange, parseBackup, removeExtra, replaceAll, setExtra, snapshot, storeInfo, type State } from '../db'
import { checkRepo, GithubError, readFile, writeFile, type GithubConfig } from './github'
import { isEmptyState, merge3, sameData, TABLES } from './merge'

const CFG_KEY = 'footprog.sync.github' // config locale à l'appareil (jamais synchronisée)
const BASE_KEY = 'sync-base' // dernier état synchronisé (pour la fusion)
const BACKUP_KEY = 'sync-replaced-backup' // données remplacées lors d'une 1re synchro

export type SyncState = 'off' | 'idle' | 'syncing' | 'error' | 'offline' | 'needs-choice'
export interface SyncStatus {
  state: SyncState
  lastSync: number | null
  message: string | null
  /** S'incrémente quand des données venues d'un autre appareil sont appliquées → les écrans se rechargent. */
  dataVersion: number
  repo: string | null
  hasReplacedBackup: boolean
}

// ------------------------------------------------------------------ état observable (useSyncExternalStore)
let status: SyncStatus = { state: 'off', lastSync: null, message: null, dataVersion: 0, repo: null, hasReplacedBackup: false }
const subs = new Set<() => void>()
const set = (patch: Partial<SyncStatus>) => { status = { ...status, ...patch }; subs.forEach((f) => f()) }
export const syncStatus = {
  get: () => status,
  subscribe: (f: () => void) => { subs.add(f); return () => { subs.delete(f) } },
}

// ------------------------------------------------------------------ configuration
export const syncAvailable = () => storeInfo().kind === 'device' // la version claude.ai est déjà synchronisée
const readConfig = (): GithubConfig | null => {
  try { return JSON.parse(localStorage.getItem(CFG_KEY) ?? 'null') } catch { return null }
}
const writeConfig = (c: GithubConfig | null) => {
  try { c ? localStorage.setItem(CFG_KEY, JSON.stringify(c)) : localStorage.removeItem(CFG_KEY) } catch { /* stockage indisponible */ }
}
export const getSyncConfig = () => {
  const c = readConfig()
  return c ? { owner: c.owner, repo: c.repo, path: c.path } : null // jamais le jeton
}

// ------------------------------------------------------------------ cœur
const tables = (s: State) => Object.fromEntries(TABLES.map((t) => [t, s[t] ?? []]))
const serialize = (s: State) => JSON.stringify({ app: 'footprog', schema: SCHEMA_VERSION, exported_at: new Date().toISOString(), data: s }, null, 1)
const device = () => (/Mobi|Android|iPhone|iPad/i.test(navigator.userAgent) ? 'téléphone' : 'ordinateur')
const msg = () => `Synchro FootProg (${device()}) ${new Date().toLocaleString('fr-FR')}`

let pendingRemote: { state: State; sha: string } | null = null
let running: Promise<void> | null = null
let again = false

async function applyRemote(next: State) {
  await replaceAll(next, true)
  set({ dataVersion: status.dataVersion + 1 })
}

async function syncOnce(cfg: GithubConfig): Promise<void> {
  for (let attempt = 0; attempt < 4; attempt++) {
    const file = await readFile(cfg)
    const local = snapshot()
    const base = await getExtra<State>(BASE_KEY)

    if (!file) { // 1er appareil : on crée le fichier
      await writeFile(cfg, serialize(local), null, msg())
      await setExtra(BASE_KEY, local)
      return
    }
    const remote = parseBackup(file.text)

    if (!base) { // 1re synchro de cet appareil avec un fichier existant
      if (isEmptyState(local) || sameData(tables(local), tables(remote))) {
        if (!sameData(tables(local), tables(remote))) await applyRemote(remote)
        await setExtra(BASE_KEY, remote)
        return
      }
      pendingRemote = { state: remote, sha: file.sha }
      set({ state: 'needs-choice', message: 'Cet appareil et GitHub ont chacun des données : choisis lesquelles garder.' })
      return
    }

    const { state: merged, report } = merge3(base, local, remote)
    if (!sameData(tables(merged), tables(remote))) {
      try {
        await writeFile(cfg, serialize(merged), file.sha, msg())
      } catch (e) {
        if (e instanceof GithubError && (e.status === 409 || e.status === 422)) continue // un autre appareil a écrit → on refusionne
        throw e
      }
    }
    const current = snapshot()
    if (sameData(tables(current), tables(local))) {
      if (!sameData(tables(merged), tables(local))) await applyRemote(merged)
    } else {
      // Modifié sur cet appareil pendant la synchro : on garde ces modifs par-dessus la fusion,
      // puis un nouveau tour les enverra.
      const { state } = merge3(local, current, merged)
      if (!sameData(tables(state), tables(current))) await applyRemote(state)
      again = true
    }
    await setExtra(BASE_KEY, merged)
    if (report.conflicts.length) set({ message: `${report.conflicts.length} élément(s) modifié(s) sur deux appareils : la version de cet appareil a été gardée.` })
    return
  }
  throw new Error('Trop d’écritures simultanées : réessaie dans un instant')
}

export function syncNow(): Promise<void> {
  const cfg = readConfig()
  if (!cfg || !syncAvailable()) return Promise.resolve()
  if (status.state === 'needs-choice') return Promise.resolve()
  if (running) { again = true; return running }
  if (!navigator.onLine) { set({ state: 'offline', message: 'Hors ligne : synchro au retour du réseau' }); return Promise.resolve() }
  set({ state: 'syncing' })
  running = (async () => {
    try {
      do { again = false; await syncOnce(cfg) } while (again)
      if (status.state === 'syncing') set({ state: 'idle', lastSync: Date.now(), message: status.message?.includes('deux appareils') ? status.message : null })
    } catch (e) {
      const offline = e instanceof GithubError && e.status === 0
      set({ state: offline ? 'offline' : 'error', message: e instanceof Error ? e.message : String(e) })
    } finally {
      running = null
    }
  })()
  return running
}

// ------------------------------------------------------------------ actions utilisateur
export async function connectGithub(c: GithubConfig) {
  const cfg = { ...c, owner: c.owner.trim(), repo: c.repo.trim(), path: (c.path || 'data.json').trim(), token: c.token.trim() }
  await checkRepo(cfg)
  writeConfig(cfg)
  await removeExtra(BASE_KEY)
  set({ state: 'idle', repo: `${cfg.owner}/${cfg.repo}`, message: null })
  await syncNow()
}

export async function disconnectGithub() {
  writeConfig(null)
  await removeExtra(BASE_KEY)
  pendingRemote = null
  set({ state: 'off', repo: null, message: null, lastSync: null })
}

/** 1re synchro d'un appareil qui a déjà des données : garder celles de GitHub ou celles de l'appareil. */
export async function resolveFirstSync(choice: 'remote' | 'local') {
  const cfg = readConfig()
  if (!cfg || !pendingRemote) return
  const local = snapshot()
  set({ state: 'syncing', message: null })
  try {
    if (choice === 'remote') {
      await setExtra(BACKUP_KEY, local) // filet de sécurité : récupérable dans « Mes données »
      await applyRemote(pendingRemote.state)
      await setExtra(BASE_KEY, pendingRemote.state)
    } else {
      await setExtra(BACKUP_KEY, pendingRemote.state)
      await writeFile(cfg, serialize(local), pendingRemote.sha, msg())
      await setExtra(BASE_KEY, local)
    }
    pendingRemote = null
    set({ state: 'idle', lastSync: Date.now(), hasReplacedBackup: true })
  } catch (e) {
    set({ state: 'error', message: e instanceof Error ? e.message : String(e) })
  }
}

/** Contenu des données remplacées lors de la 1re synchro (JSON de sauvegarde), si disponible. */
export async function replacedBackupJson(): Promise<string | null> {
  const s = await getExtra<State>(BACKUP_KEY)
  return s ? serialize(s) : null
}

// ------------------------------------------------------------------ démarrage et déclencheurs automatiques
let started = false
export async function startSync() {
  if (started || !syncAvailable()) return
  started = true
  const cfg = readConfig()
  set({ hasReplacedBackup: (await getExtra(BACKUP_KEY)) !== null })
  if (cfg) set({ state: 'idle', repo: `${cfg.owner}/${cfg.repo}` })
  let timer: ReturnType<typeof setTimeout> | undefined
  onLocalChange(() => { clearTimeout(timer); timer = setTimeout(() => void syncNow(), 4000) })
  window.addEventListener('online', () => void syncNow())
  let lastFocus = 0
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible' && Date.now() - lastFocus > 15000) { lastFocus = Date.now(); void syncNow() }
  })
  setInterval(() => { if (document.visibilityState === 'visible') void syncNow() }, 120000)
  if (cfg) await syncNow()
}

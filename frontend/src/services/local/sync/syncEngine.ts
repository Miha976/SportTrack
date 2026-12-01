// Synchronisation entre appareils. L'app garde ses données en local (hors ligne) et les synchronise
// avec UN fournisseur distant :
//   - compte FootProg (Supabase) : tables PostgreSQL partagées avec le client bureau et le moteur ;
//   - ou fichier data.json dans un dépôt GitHub privé (solution précédente, toujours disponible).
//
// Quand ? au démarrage, ~4 s après chaque modification locale, au retour du réseau,
// quand l'app revient au premier plan, et toutes les 2 min tant qu'elle est ouverte.
// Comment ? lecture distante → fusion à 3 voies (base = dernier état synchronisé de CET appareil)
// → écriture des écarts. GitHub : écriture conditionnelle au sha (conflit → on recommence).
import { SCHEMA_VERSION, getExtra, onLocalChange, parseBackup, removeExtra, replaceAll, setExtra, snapshot, storeInfo, type State } from '../db'
import { checkRepo, GithubError, readFile, writeFile, type GithubConfig } from './github'
import { isEmptyState, merge3, sameData, TABLES } from './merge'
import * as Sb from './supabase'

const CFG_KEY = 'footprog.sync.github' // config GitHub locale à l'appareil (jamais synchronisée)
const BACKUP_KEY = 'sync-replaced-backup' // données remplacées lors d'une 1re synchro

export type SyncState = 'off' | 'idle' | 'syncing' | 'error' | 'offline' | 'needs-choice'
export interface SyncStatus {
  state: SyncState
  lastSync: number | null
  message: string | null
  /** S'incrémente quand des données venues d'un autre appareil sont appliquées → les écrans se rechargent. */
  dataVersion: number
  /** Cible affichée : « compte x@y » ou « owner/repo ». */
  repo: string | null
  provider: 'supabase' | 'github' | null
  account: string | null
  hasReplacedBackup: boolean
}

// ------------------------------------------------------------------ état observable (useSyncExternalStore)
let status: SyncStatus = { state: 'off', lastSync: null, message: null, dataVersion: 0, repo: null, provider: null, account: null, hasReplacedBackup: false }
const subs = new Set<() => void>()
const set = (patch: Partial<SyncStatus>) => { status = { ...status, ...patch }; subs.forEach((f) => f()) }
export const syncStatus = {
  get: () => status,
  subscribe: (f: () => void) => { subs.add(f); return () => { subs.delete(f) } },
}

// ------------------------------------------------------------------ fournisseurs
class ConflictError extends Error {}
interface RemoteSnapshot { state: State; version: string | null }
interface Remote {
  id: 'supabase' | 'github'
  label: string
  /** null = rien côté distant (premier appareil). */
  read(): Promise<RemoteSnapshot | null>
  /** Écrit `next` ; `prev` = ce qui a été lu (pour n'envoyer que les écarts / contrôler les conflits). */
  write(next: State, prev: RemoteSnapshot | null): Promise<void>
  /** Forme dans laquelle le distant renvoie les données (évite de faux écarts). */
  normalize(s: State): State
}

const serialize = (s: State) => JSON.stringify({ app: 'footprog', schema: SCHEMA_VERSION, exported_at: new Date().toISOString(), data: s }, null, 1)
const device = () => (/Mobi|Android|iPhone|iPad/i.test(navigator.userAgent) ? 'téléphone' : 'ordinateur')
const EMPTY: State = { nextId: 1, exercises: [], goals: [], programs: [], workouts: [], sleep: [], suggestions: [] }

const githubRemote = (cfg: GithubConfig): Remote => ({
  id: 'github',
  label: 'GitHub',
  async read() {
    const f = await readFile(cfg)
    return f ? { state: parseBackup(f.text), version: f.sha } : null
  },
  async write(next, prev) {
    try {
      await writeFile(cfg, serialize(next), prev?.version ?? null, `Synchro FootProg (${device()}) ${new Date().toLocaleString('fr-FR')}`)
    } catch (e) {
      if (e instanceof GithubError && (e.status === 409 || e.status === 422)) throw new ConflictError()
      throw e
    }
  },
  normalize: (s) => s,
})

const supabaseRemote = (): Remote => ({
  id: 'supabase',
  label: 'ton compte FootProg',
  async read() {
    const t = await Sb.readAll()
    return Sb.isEmptyTables(t) ? null : { state: Sb.tablesToState(t, snapshot().nextId), version: null }
  },
  async write(next, prev) {
    await Sb.writeDiff(Sb.stateToTables(prev?.state ?? EMPTY), Sb.stateToTables(next))
  },
  normalize: Sb.normalize,
})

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

/** Le compte FootProg (Supabase) est prioritaire ; sinon le dépôt GitHub s'il est configuré. */
async function activeRemote(): Promise<Remote | null> {
  if (!syncAvailable()) return null
  if (await Sb.currentUser().catch(() => null)) return supabaseRemote()
  const cfg = readConfig()
  return cfg ? githubRemote(cfg) : null
}
// « sync-base » (sans suffixe) = clé historique de la synchro GitHub, conservée.
const baseKey = (r: Remote) => (r.id === 'github' ? 'sync-base' : `sync-base-${r.id}`)

async function refreshTarget() {
  const user = await Sb.currentUser().catch(() => null)
  const cfg = readConfig()
  const on = (s: SyncState): SyncState => (s === 'off' ? 'idle' : s)
  if (user) set({ provider: 'supabase', account: user.email, repo: `compte ${user.email}`, state: on(status.state) })
  else if (cfg) set({ provider: 'github', account: null, repo: `${cfg.owner}/${cfg.repo}`, state: on(status.state) })
  else set({ provider: null, account: null, repo: null, state: 'off', lastSync: null })
}

// ------------------------------------------------------------------ cœur
const tables = (s: State) => Object.fromEntries(TABLES.map((t) => [t, s[t] ?? []]))

let pending: { remote: Remote; snap: RemoteSnapshot } | null = null
let running: Promise<void> | null = null
let again = false

async function applyRemote(next: State) {
  await replaceAll(next, true)
  set({ dataVersion: status.dataVersion + 1 })
}

async function syncOnce(remote: Remote): Promise<void> {
  const key = baseKey(remote)
  for (let attempt = 0; attempt < 4; attempt++) {
    const snap = await remote.read()
    const local = remote.normalize(snapshot())
    const base = await getExtra<State>(key)

    if (!snap) { // rien côté distant : cet appareil envoie tout (ex. migration vers le compte)
      await remote.write(local, null)
      await setExtra(key, local)
      return
    }
    const rem = snap.state

    if (!base) { // 1re synchro de cet appareil avec des données distantes existantes
      if (isEmptyState(local) || sameData(tables(local), tables(rem))) {
        if (!sameData(tables(local), tables(rem))) await applyRemote(rem)
        await setExtra(key, rem)
        return
      }
      pending = { remote, snap }
      set({ state: 'needs-choice', message: `Cet appareil et ${remote.label} ont chacun des données : choisis lesquelles garder.` })
      return
    }

    const { state: merged, report } = merge3(base, local, rem)
    if (!sameData(tables(merged), tables(rem))) {
      try {
        await remote.write(merged, snap)
      } catch (e) {
        if (e instanceof ConflictError) continue // un autre appareil a écrit → on refusionne
        throw e
      }
    }
    const current = remote.normalize(snapshot())
    if (sameData(tables(current), tables(local))) {
      if (!sameData(tables(merged), tables(current))) await applyRemote(merged)
    } else {
      // Modifié sur cet appareil pendant la synchro : on garde ces modifs par-dessus la fusion,
      // puis un nouveau tour les enverra.
      const { state } = merge3(local, current, merged)
      if (!sameData(tables(state), tables(current))) await applyRemote(state)
      again = true
    }
    await setExtra(key, merged)
    if (report.conflicts.length) set({ message: `${report.conflicts.length} élément(s) modifié(s) sur deux appareils : la version de cet appareil a été gardée.` })
    return
  }
  throw new Error('Trop d’écritures simultanées : réessaie dans un instant')
}

export async function syncNow(): Promise<void> {
  if (status.state === 'needs-choice') return
  if (running) { again = true; return running }
  const remote = await activeRemote()
  if (!remote) return
  if (!navigator.onLine) { set({ state: 'offline', message: 'Hors ligne : synchro au retour du réseau' }); return }
  set({ state: 'syncing' })
  running = (async () => {
    try {
      do { again = false; await syncOnce(remote) } while (again)
      if (status.state === 'syncing') set({ state: 'idle', lastSync: Date.now(), message: status.message?.includes('deux appareils') ? status.message : null })
    } catch (e) {
      const offline = (e instanceof GithubError && e.status === 0) || /Failed to fetch|NetworkError|Load failed/i.test(String(e))
      set({ state: offline ? 'offline' : 'error', message: offline ? 'Hors ligne : synchro au retour du réseau' : e instanceof Error ? e.message : String(e) })
    } finally {
      running = null
    }
  })()
  return running
}

// ------------------------------------------------------------------ actions : GitHub
export async function connectGithub(c: GithubConfig) {
  const cfg = { ...c, owner: c.owner.trim(), repo: c.repo.trim(), path: (c.path || 'data.json').trim(), token: c.token.trim() }
  await checkRepo(cfg)
  writeConfig(cfg)
  await removeExtra('sync-base')
  set({ message: null })
  await refreshTarget()
  await syncNow()
}

export async function disconnectGithub() {
  writeConfig(null)
  await removeExtra('sync-base')
  pending = null
  if (status.provider === 'github') set({ state: 'off', message: null })
  await refreshTarget()
}

// ------------------------------------------------------------------ actions : compte FootProg (Supabase)
export const accountAvailable = () => syncAvailable() && Sb.supabaseConfigured()
export const sendLoginCode = (email: string) => Sb.sendLoginCode(email)

export async function verifyLoginCode(email: string, code: string) {
  await Sb.verifyLoginCode(email, code)
  await removeExtra('sync-base-supabase')
  pending = null
  set({ state: 'idle', message: null })
  await refreshTarget()
  await syncNow()
}

export async function signOutAccount() {
  await Sb.signOut()
  await removeExtra('sync-base-supabase')
  pending = null
  set({ state: 'off', message: null })
  await refreshTarget()
}

// ------------------------------------------------------------------ 1re synchro : choix
/** 1re synchro d'un appareil qui a déjà des données : garder celles du distant ou celles de l'appareil. */
export async function resolveFirstSync(choice: 'remote' | 'local') {
  if (!pending) return
  const { remote, snap } = pending
  const local = remote.normalize(snapshot())
  set({ state: 'syncing', message: null })
  try {
    if (choice === 'remote') {
      await setExtra(BACKUP_KEY, local) // filet de sécurité : récupérable dans Réglages
      await applyRemote(snap.state)
      await setExtra(baseKey(remote), snap.state)
    } else {
      await setExtra(BACKUP_KEY, snap.state)
      await remote.write(local, snap)
      await setExtra(baseKey(remote), local)
    }
    pending = null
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
  set({ hasReplacedBackup: (await getExtra(BACKUP_KEY)) !== null })
  Sb.onAuthChange(() => { void refreshTarget().then(() => syncNow()) })
  await refreshTarget()
  let timer: ReturnType<typeof setTimeout> | undefined
  onLocalChange(() => { clearTimeout(timer); timer = setTimeout(() => void syncNow(), 4000) })
  window.addEventListener('online', () => void syncNow())
  let lastFocus = 0
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible' && Date.now() - lastFocus > 15000) { lastFocus = Date.now(); void syncNow() }
  })
  setInterval(() => { if (document.visibilityState === 'visible') void syncNow() }, 120000)
  await syncNow()
}

// Compte FootProg (Supabase) : connexion par code reçu par e-mail, lecture/écriture des tables.
// La clé « publishable » est publique par nature : ce sont les règles RLS qui protègent les données.
import { createClient, type SupabaseClient } from '@supabase/supabase-js'
import type { State } from '../db'
import { sameData } from './merge'
import { diffTables, isEmptyTables, stateToTables, tablesToState, WRITE_ORDER, type Row, type TableName, type Tables } from './supabaseMapping'

const URL = import.meta.env.VITE_SUPABASE_URL
const KEY = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY
export const supabaseConfigured = () => Boolean(URL && KEY)

let client: SupabaseClient | null = null
export function supabase(): SupabaseClient | null {
  if (!supabaseConfigured()) return null
  client ??= createClient(URL!, KEY!, {
    auth: { persistSession: true, autoRefreshToken: true, detectSessionInUrl: true, flowType: 'implicit', storageKey: 'footprog.auth' },
  })
  return client
}

const fail = (what: string, e: { message?: string } | null) => {
  if (e) throw new Error(`${what} : ${e.message ?? 'erreur Supabase'}`)
}

// ------------------------------------------------------------------ connexion
export async function currentUser(): Promise<{ id: string; email: string } | null> {
  const sb = supabase()
  if (!sb) return null
  const { data } = await sb.auth.getSession()
  const u = data.session?.user
  return u ? { id: u.id, email: u.email ?? '' } : null
}

/** Envoie l'e-mail de connexion (code à saisir, et lien en secours). Crée le compte au besoin. */
export async function sendLoginCode(email: string) {
  const sb = supabase()!
  const { error } = await sb.auth.signInWithOtp({
    email: email.trim(),
    options: { shouldCreateUser: true, emailRedirectTo: window.location.href.split('#')[0] },
  })
  if (error) throw new Error(error.status === 429 ? 'Trop de demandes : attends une minute avant de redemander un code' : error.message)
}

export async function verifyLoginCode(email: string, code: string) {
  const sb = supabase()!
  const { error } = await sb.auth.verifyOtp({ email: email.trim(), token: code.trim(), type: 'email' })
  if (error) throw new Error(/expired|invalid/i.test(error.message) ? 'Code invalide ou expiré : redemande un code' : error.message)
}

export async function signOut() {
  await supabase()?.auth.signOut()
}

export function onAuthChange(fn: () => void) {
  supabase()?.auth.onAuthStateChange((event) => {
    if (event === 'SIGNED_IN' || event === 'SIGNED_OUT') setTimeout(fn, 0) // hors du rappel (recommandé par supabase-js)
  })
}

// ------------------------------------------------------------------ données
async function readTable(sb: SupabaseClient, t: TableName): Promise<Row[]> {
  const out: Row[] = []
  for (let from = 0; ; from += 1000) {
    const { data, error } = await sb.from(t).select('*').order('id').range(from, from + 999)
    fail(`Lecture ${t}`, error)
    out.push(...((data ?? []) as Row[]))
    if (!data || data.length < 1000) return out
  }
}

export async function readAll(): Promise<Tables> {
  const sb = supabase()!
  const entries = await Promise.all(WRITE_ORDER.map(async (t) => [t, await readTable(sb, t)] as const))
  const tables = Object.fromEntries(entries) as Tables
  tables.exercises = tables.exercises.filter((e) => e.is_custom) // la bibliothèque commune n'est pas à moi
  return tables
}

/** Applique les écarts entre l'état distant connu et l'état voulu (ajouts/modifs puis suppressions). */
export async function writeDiff(from: Tables, to: Tables) {
  const sb = supabase()!
  const { upserts, deletes } = diffTables(from, to, sameData)
  for (const t of WRITE_ORDER) {
    const rows = upserts[t]
    for (let i = 0; rows && i < rows.length; i += 500) {
      const { error } = await sb.from(t).upsert(rows.slice(i, i + 500), { onConflict: 'id' })
      fail(`Écriture ${t}`, error)
    }
  }
  for (const t of [...WRITE_ORDER].reverse()) {
    const ids = deletes[t]
    for (let i = 0; ids && i < ids.length; i += 200) {
      const { error } = await sb.from(t).delete().in('id', ids.slice(i, i + 200))
      fail(`Suppression ${t}`, error)
    }
  }
}

/** Forme normalisée de l'état (champs anciens complétés), identique à ce que renvoie la base. */
export const normalize = (s: State): State => tablesToState(stateToTables(s), s.nextId)
export { isEmptyTables, stateToTables, tablesToState }

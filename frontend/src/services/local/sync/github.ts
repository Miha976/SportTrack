// Client minimal de l'API GitHub « contents » : un fichier JSON dans un dépôt privé.
// L'API autorise les appels depuis le navigateur (CORS) avec un jeton personnel.

export interface GithubConfig {
  owner: string
  repo: string
  path: string // ex. data.json
  token: string
  /** Pour les tests : autre adresse d'API. */
  apiBase?: string
}

export class GithubError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

const api = (c: GithubConfig) => c.apiBase ?? 'https://api.github.com'
const enc = (s: string) => s.split('/').map(encodeURIComponent).join('/')

async function call<T>(c: GithubConfig, method: string, url: string, body?: unknown): Promise<T | null> {
  let res: Response
  try {
    res = await fetch(`${api(c)}${url}`, {
      method,
      headers: {
        Accept: 'application/vnd.github+json',
        Authorization: `Bearer ${c.token}`,
        'X-GitHub-Api-Version': '2022-11-28',
        ...(body ? { 'Content-Type': 'application/json' } : {}),
      },
      body: body ? JSON.stringify(body) : undefined,
      cache: 'no-store',
    })
  } catch {
    throw new GithubError(0, 'Pas de connexion à GitHub (hors ligne ?)')
  }
  if (res.status === 404 && method === 'GET') return null
  if (!res.ok) {
    let msg = res.statusText
    try { msg = (await res.json()).message ?? msg } catch { /* corps non JSON */ }
    const human: Record<number, string> = {
      401: 'Jeton refusé (expiré ou mal copié)',
      403: 'Accès refusé : le jeton doit avoir « Contents : Read and write » sur ce dépôt',
      404: 'Dépôt introuvable, ou le jeton n’y a pas accès',
      409: 'Le fichier a changé entre-temps',
      422: 'Le fichier a changé entre-temps',
    }
    throw new GithubError(res.status, human[res.status] ?? `GitHub : ${msg}`)
  }
  return (res.status === 204 ? null : await res.json()) as T
}

// Base64 UTF-8 (les accents passent)
const toB64 = (text: string) => {
  const bytes = new TextEncoder().encode(text)
  let bin = ''
  for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000))
  return btoa(bin)
}
const fromB64 = (b64: string) => new TextDecoder().decode(Uint8Array.from(atob(b64.replace(/\s/g, '')), (c) => c.charCodeAt(0)))

/** Vérifie le jeton et l'accès au dépôt ; refuse un dépôt public (données personnelles). */
export async function checkRepo(c: GithubConfig) {
  const r = await call<{ private: boolean; full_name: string; permissions?: { push?: boolean } }>(c, 'GET', `/repos/${enc(c.owner)}/${enc(c.repo)}`)
  if (!r) throw new GithubError(404, 'Dépôt introuvable, ou le jeton n’y a pas accès')
  if (!r.private) throw new GithubError(400, `Le dépôt ${r.full_name} est public : utilise un dépôt privé pour tes données`)
  return r
}

/** Lit le fichier : contenu + sha (null s'il n'existe pas encore). */
export async function readFile(c: GithubConfig): Promise<{ text: string; sha: string } | null> {
  const f = await call<{ sha: string; content?: string; encoding?: string }>(c, 'GET', `/repos/${enc(c.owner)}/${enc(c.repo)}/contents/${enc(c.path)}`)
  if (!f) return null
  if (f.content && f.encoding === 'base64') return { text: fromB64(f.content), sha: f.sha }
  // Fichier > 1 Mo : l'API contents ne renvoie pas le contenu → on passe par le blob.
  const blob = await call<{ content: string }>(c, 'GET', `/repos/${enc(c.owner)}/${enc(c.repo)}/git/blobs/${f.sha}`)
  return { text: fromB64(blob!.content), sha: f.sha }
}

/** Écrit le fichier. `sha` = version lue : si quelqu'un a écrit entre-temps → GithubError 409. */
export async function writeFile(c: GithubConfig, text: string, sha: string | null, message: string) {
  const r = await call<{ content: { sha: string } }>(c, 'PUT', `/repos/${enc(c.owner)}/${enc(c.repo)}/contents/${enc(c.path)}`, {
    message, content: toB64(text), ...(sha ? { sha } : {}),
  })
  return r!.content.sha
}

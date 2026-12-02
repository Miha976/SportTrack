// Gestion des données (sauvegarde, démo, synchro) — écran Réglages.
import { Cloud, CloudUpload, Copy, Database, Download, LogIn, LogOut, Mail, RefreshCw, RotateCcw, Sparkles, Unplug, Upload, UserRound } from 'lucide-react'
import type { useDataViewModel } from '../../viewmodels/useDataViewModel'
import { syncLabel, useSyncViewModel } from '../../viewmodels/useSyncViewModel'
import { accountFeatureAvailable, useAccountViewModel } from '../../viewmodels/useAccountViewModel'
import { Card, cssVars, ErrorBox, Field } from './ui'

const TOKEN_URL = 'https://github.com/settings/personal-access-tokens/new'
const NEW_REPO_URL = 'https://github.com/new'

/** Choix à la 1re synchro + copie des données remplacées (commun au compte et à GitHub). */
function FirstSyncChoice({ vm, target }: { vm: ReturnType<typeof useSyncViewModel>; target: string }) {
  const st = vm.status
  return (
    <>
      {st.state === 'needs-choice' && (
        <div className="row wrap mt" style={{ gap: 8 }}>
          <button className="btn primary" disabled={vm.busy} onClick={vm.keepRemote}><Download size={15} /> Garder celles de {target}</button>
          <button className="btn" disabled={vm.busy} onClick={vm.keepLocal}><CloudUpload size={15} /> Garder celles de cet appareil</button>
        </div>
      )}
      {st.hasReplacedBackup && <button className="btn ghost mt" onClick={vm.downloadReplaced}><Download size={15} /> Données remplacées (copie)</button>}
    </>
  )
}

export function AccountCard() {
  const vm = useAccountViewModel()
  const sync = useSyncViewModel()
  if (!vm.available) return null
  const label = syncLabel(vm.status)
  return (
    <Card title={<span className="row"><UserRound size={16} /> Compte et synchronisation</span>} style={{ marginBottom: 16 }}
      sub={vm.signedIn ? undefined : 'Tes données sur tous tes appareils et sur le client bureau. L’app reste utilisable hors ligne.'}>
      <ErrorBox error={vm.error} />
      {vm.signedIn ? (
        <>
          <div className="row wrap" style={{ gap: 8 }}>
            <b style={{ overflowWrap: 'anywhere' }}>{vm.account}</b>
            <span className="storage-pill" style={cssVars({ '--c': label.color })}><i />{label.text}</span>
          </div>
          {vm.status.message && vm.status.state !== 'error' && <div className="note mt">{vm.status.message}</div>}
          <FirstSyncChoice vm={sync} target="ton compte" />
          <div className="row wrap mt" style={{ gap: 8 }}>
            <button className="btn sm" disabled={vm.busy || vm.status.state === 'needs-choice'} onClick={vm.syncNow}><RefreshCw size={14} /> Synchroniser</button>
            <button className="btn sm ghost" disabled={vm.busy} onClick={vm.signOut}><LogOut size={14} /> Se déconnecter</button>
          </div>
          <SyncCard bare />
        </>
      ) : vm.step === 'email' ? (
        <div className="form">
          <Field label="Adresse e-mail"><input className="input" type="email" inputMode="email" autoComplete="email" value={vm.email} onChange={(e) => vm.setEmail(e.target.value)} placeholder="toi@exemple.fr" /></Field>
          <div className="faint">Pas de mot de passe : un code arrive par e-mail. Tes données actuelles sont envoyées à la première connexion.</div>
          <div><button className="btn primary" disabled={vm.busy} onClick={vm.sendCode}><Mail size={15} /> Recevoir un code</button></div>
          <details className="more"><summary>Autre méthode : dépôt GitHub privé</summary><SyncCard bare /></details>
        </div>
      ) : (
        <div className="form">
          {vm.info && <div className="note">{vm.info}</div>}
          <Field label="Code reçu par e-mail"><input className="input" inputMode="numeric" autoComplete="one-time-code" value={vm.code} onChange={(e) => vm.setCode(e.target.value)} placeholder="123456" style={{ letterSpacing: '0.2em', fontSize: 20 }} /></Field>
          <div className="row wrap" style={{ gap: 8 }}>
            <button className="btn primary" disabled={vm.busy} onClick={vm.verify}><LogIn size={15} /> Se connecter</button>
            <button className="btn ghost" disabled={vm.busy} onClick={vm.back}>Changer d'adresse</button>
          </div>
        </div>
      )}
    </Card>
  )
}

/** Synchro par dépôt GitHub (ancienne méthode). `bare` : intégrée à la carte Compte, sans cadre. */
export function SyncCard({ bare }: { bare?: boolean } = {}) {
  const vm = useSyncViewModel()
  if (!vm.available) return null
  const st = vm.status
  const label = syncLabel(st)
  if (st.provider === 'supabase') {
    return vm.config ? (
      <div className="note mt row wrap" style={{ gap: 8, justifyContent: 'space-between' }}>
        <span>Ancienne synchro GitHub encore enregistrée sur cet appareil.</span>
        <button className="btn sm ghost" disabled={vm.busy} onClick={vm.disconnect}><Unplug size={14} /> La retirer</button>
      </div>
    ) : null
  }
  if (!bare && accountFeatureAvailable()) return null // gérée dans la carte Compte
  const Wrap = ({ children }: { children: React.ReactNode }) => bare ? <div className="mt">{children}</div> : (
    <Card title={<span className="row"><Cloud size={16} /> Synchronisation entre appareils</span>} style={{ marginBottom: 16 }}
      sub="Tes données dans un fichier d'un dépôt GitHub privé. L'app reste utilisable hors ligne.">{children}</Card>
  )
  return (
    <Wrap>
      <ErrorBox error={vm.error} />
      {vm.config ? (
        <>
          <span className="storage-pill" style={cssVars({ '--c': label.color })}><i />{label.text}</span>
          <p className="faint">Dépôt <b>{vm.config.owner}/{vm.config.repo}</b> · fichier <b>{vm.config.path}</b>. Synchro automatique : au démarrage, après chaque modification, au retour du réseau et toutes les 2 min.</p>
          {st.message && st.state !== 'error' && <div className="note">{st.message}</div>}
          <FirstSyncChoice vm={vm} target="GitHub" />
          <div className="row wrap mt" style={{ gap: 8 }}>
            <button className="btn" disabled={vm.busy || st.state === 'needs-choice'} onClick={vm.syncNow}><RefreshCw size={15} /> Synchroniser maintenant</button>
            <button className="btn ghost" disabled={vm.busy} onClick={vm.disconnect}><Unplug size={15} /> Déconnecter</button>
          </div>
        </>
      ) : (
        <div className="form">
          <ol className="muted" style={{ margin: 0, paddingLeft: 18, lineHeight: 1.7, fontSize: 14 }}>
            <li>Crée un dépôt <b>privé</b> vide, par exemple <code>SportTrack-data</code> : <a href={NEW_REPO_URL} target="_blank" rel="noreferrer">github.com/new</a>.</li>
            <li>Crée un jeton « fine-grained » : <a href={TOKEN_URL} target="_blank" rel="noreferrer">github.com/settings/personal-access-tokens/new</a>. <i>Repository access</i> → « Only select repositories » → ce dépôt ; <i>Permissions</i> → <b>Contents : Read and write</b>.</li>
            <li>Colle-le ci-dessous, sur chaque appareil (une seule fois).</li>
          </ol>
          <div className="two">
            <Field label="Compte GitHub"><input className="input" value={vm.form.owner} placeholder="ton-compte" autoCapitalize="off" autoCorrect="off" onChange={(e) => vm.update({ owner: e.target.value })} /></Field>
            <Field label="Dépôt privé"><input className="input" value={vm.form.repo} autoCapitalize="off" autoCorrect="off" onChange={(e) => vm.update({ repo: e.target.value })} /></Field>
          </div>
          <Field label="Jeton (github_pat_…)"><input className="input" type="password" value={vm.form.token} autoComplete="off" onChange={(e) => vm.update({ token: e.target.value })} /></Field>
          <div className="faint">Le jeton reste dans ce navigateur. Il ne donne accès qu'à ce dépôt et tu peux le révoquer à tout moment sur GitHub.</div>
          <div><button className="btn primary" disabled={vm.busy} onClick={vm.connect}><Cloud size={15} /> Connecter et synchroniser</button></div>
        </div>
      )}
    </Wrap>
  )
}

export function DataCard({ data, synced }: { data: ReturnType<typeof useDataViewModel>; synced?: boolean }) {
  const info = data.info!
  const color = info.kind === 'claude' ? '#0aac23' : info.kind === 'device' ? '#338ced' : '#dc3c3d'
  return (
    <Card title={<span className="row"><Database size={16} /> Sauvegarde</span>} style={{ marginBottom: 16 }}
      sub={Object.entries(info.counts).map(([k, v]) => `${v} ${k}`).join(' · ')}>
      {!synced && <span className="storage-pill" style={cssVars({ '--c': color })}><i />{info.label}</span>}
      {!synced && info.kind !== 'claude' && <p className="faint">Sans compte, les données restent dans ce navigateur : exporte une sauvegarde de temps en temps.</p>}
      <div className={`row wrap${synced ? '' : ' mt'}`} style={{ gap: 8 }}>
        <button className="btn sm" disabled={data.busy} onClick={data.exportBackup}><Download size={14} /> Exporter</button>
        <label className="btn sm" style={{ cursor: 'pointer' }}><Upload size={14} /> Restaurer
          <input type="file" accept=".json,application/json" hidden onChange={(e) => { const f = e.target.files?.[0]; if (f) data.importBackup(f); e.target.value = '' }} />
        </label>
      </div>
      <details className="more">
        <summary>Plus d’options</summary>
        <div className="row wrap" style={{ gap: 8 }}>
          <button className="btn sm ghost" disabled={data.busy} onClick={data.copyBackup}><Copy size={14} /> Copier le JSON</button>
          <button className="btn sm ghost" disabled={data.busy} onClick={data.loadDemo}><Sparkles size={14} /> Données de démo</button>
          <button className="btn sm ghost danger" disabled={data.busy} onClick={data.reset}><RotateCcw size={14} /> Tout effacer</button>
        </div>
      </details>
      {data.message && <div className="note mt">{data.message}</div>}
    </Card>
  )
}


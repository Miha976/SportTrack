// Gestion des données (sauvegarde, démo, synchro) — écran Réglages.
import { Cloud, CloudUpload, Copy, Database, Download, LogIn, LogOut, Mail, RefreshCw, RotateCcw, Sparkles, Unplug, Upload, UserRound } from 'lucide-react'
import type { useDataViewModel } from '../../viewmodels/useDataViewModel'
import { syncLabel, useSyncViewModel } from '../../viewmodels/useSyncViewModel'
import { useAccountViewModel } from '../../viewmodels/useAccountViewModel'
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
    <Card title={<span className="row"><UserRound size={16} /> Compte FootProg</span>} style={{ marginBottom: 16 }}
      sub="Tes données dans ta base en ligne, sur tous tes appareils et dans le futur client bureau. L'app reste utilisable hors ligne.">
      <ErrorBox error={vm.error} />
      {vm.signedIn ? (
        <>
          <div className="row wrap" style={{ gap: 8 }}>
            <span className="tag">Connecté : <b>{vm.account}</b></span>
            <span className="storage-pill" style={cssVars({ '--c': label.color })}><i />{label.text}</span>
          </div>
          {vm.status.message && vm.status.state !== 'error' && <div className="note mt">{vm.status.message}</div>}
          <FirstSyncChoice vm={sync} target="ton compte" />
          <div className="row wrap mt" style={{ gap: 8 }}>
            <button className="btn" disabled={vm.busy || vm.status.state === 'needs-choice'} onClick={vm.syncNow}><RefreshCw size={15} /> Synchroniser maintenant</button>
            <button className="btn ghost" disabled={vm.busy} onClick={vm.signOut}><LogOut size={15} /> Se déconnecter</button>
          </div>
        </>
      ) : vm.step === 'email' ? (
        <div className="form">
          <Field label="Adresse e-mail"><input className="input" type="email" inputMode="email" autoComplete="email" value={vm.email} onChange={(e) => vm.setEmail(e.target.value)} placeholder="toi@exemple.fr" /></Field>
          <div className="faint">Pas de mot de passe : tu reçois un code à 6 chiffres par e-mail. Le compte est créé à la première connexion ; tes données actuelles y sont envoyées.</div>
          <div><button className="btn primary" disabled={vm.busy} onClick={vm.sendCode}><Mail size={15} /> Recevoir un code</button></div>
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

export function SyncCard() {
  const vm = useSyncViewModel()
  if (!vm.available) return null
  const st = vm.status
  const label = syncLabel(st)
  if (st.provider === 'supabase') {
    return vm.config ? (
      <Card title={<span className="row"><Cloud size={16} /> Synchro GitHub (en pause)</span>} style={{ marginBottom: 16 }}
        sub="Ton compte FootProg remplace la synchro par dépôt GitHub sur cet appareil.">
        <button className="btn ghost" disabled={vm.busy} onClick={vm.disconnect}><Unplug size={15} /> Retirer la synchro GitHub</button>
      </Card>
    ) : null
  }
  return (
    <Card title={<span className="row"><Cloud size={16} /> Synchronisation entre appareils</span>} style={{ marginBottom: 16 }}
      sub="Tes données dans un fichier d'un dépôt GitHub privé. L'app reste utilisable hors ligne.">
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
    </Card>
  )
}

export function DataCard({ data }: { data: ReturnType<typeof useDataViewModel> }) {
  const info = data.info!
  const color = info.kind === 'claude' ? '#0aac23' : info.kind === 'device' ? '#338ced' : '#dc3c3d'
  return (
    <Card title={<span className="row"><Database size={16} /> Mes données</span>} className="mt" style={{ marginBottom: 16 }}
      sub={Object.entries(info.counts).map(([k, v]) => `${v} ${k}`).join(' · ')}>
      <span className="storage-pill" style={cssVars({ '--c': color })}><i />{info.label}</span>
      {info.kind !== 'claude' && <p className="faint">Les données restent dans ce navigateur : exporte une sauvegarde de temps en temps (changement de téléphone, nettoyage du navigateur).</p>}
      <div className="row wrap mt" style={{ gap: 8 }}>
        <button className="btn" disabled={data.busy} onClick={data.exportBackup}><Download size={15} /> Exporter</button>
        <button className="btn" disabled={data.busy} onClick={data.copyBackup}><Copy size={15} /> Copier</button>
        <label className="btn" style={{ cursor: 'pointer' }}><Upload size={15} /> Restaurer
          <input type="file" accept=".json,application/json" hidden onChange={(e) => { const f = e.target.files?.[0]; if (f) data.importBackup(f); e.target.value = '' }} />
        </label>
        <button className="btn ghost" disabled={data.busy} onClick={data.loadDemo}><Sparkles size={15} /> Démo</button>
        <button className="btn ghost danger" disabled={data.busy} onClick={data.reset}><RotateCcw size={15} /> Tout effacer</button>
      </div>
      {data.message && <div className="note mt">{data.message}</div>}
    </Card>
  )
}


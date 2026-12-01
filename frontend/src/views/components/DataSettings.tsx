// Gestion des données (sauvegarde, démo, synchro) — écran Réglages.
import { Cloud, CloudUpload, Copy, Database, Download, RefreshCw, RotateCcw, Sparkles, Unplug, Upload } from 'lucide-react'
import type { useDataViewModel } from '../../viewmodels/useDataViewModel'
import { syncLabel, useSyncViewModel } from '../../viewmodels/useSyncViewModel'
import { Card, cssVars, ErrorBox, Field } from './ui'

const TOKEN_URL = 'https://github.com/settings/personal-access-tokens/new'
const NEW_REPO_URL = 'https://github.com/new'

export function SyncCard() {
  const vm = useSyncViewModel()
  if (!vm.available) return null
  const st = vm.status
  const label = syncLabel(st)
  return (
    <Card title={<span className="row"><Cloud size={16} /> Synchronisation entre appareils</span>} style={{ marginBottom: 16 }}
      sub="Tes données dans un fichier d'un dépôt GitHub privé. L'app reste utilisable hors ligne.">
      <ErrorBox error={vm.error} />
      {vm.config ? (
        <>
          <span className="storage-pill" style={cssVars({ '--c': label.color })}><i />{label.text}</span>
          <p className="faint">Dépôt <b>{vm.config.owner}/{vm.config.repo}</b> · fichier <b>{vm.config.path}</b>. Synchro automatique : au démarrage, après chaque modification, au retour du réseau et toutes les 2 min.</p>
          {st.message && st.state !== 'error' && <div className="note">{st.message}</div>}
          {st.state === 'needs-choice' && (
            <div className="row wrap mt" style={{ gap: 8 }}>
              <button className="btn primary" disabled={vm.busy} onClick={vm.keepRemote}><Download size={15} /> Garder celles de GitHub</button>
              <button className="btn" disabled={vm.busy} onClick={vm.keepLocal}><CloudUpload size={15} /> Garder celles de cet appareil</button>
            </div>
          )}
          <div className="row wrap mt" style={{ gap: 8 }}>
            <button className="btn" disabled={vm.busy || st.state === 'needs-choice'} onClick={vm.syncNow}><RefreshCw size={15} /> Synchroniser maintenant</button>
            <button className="btn ghost" disabled={vm.busy} onClick={vm.disconnect}><Unplug size={15} /> Déconnecter</button>
            {st.hasReplacedBackup && <button className="btn ghost" onClick={vm.downloadReplaced}><Download size={15} /> Données remplacées (copie)</button>}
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


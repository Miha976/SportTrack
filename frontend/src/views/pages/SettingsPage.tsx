import { LayoutGrid } from 'lucide-react'
import { UI_LITE, UI_LITE_AVAILABLE, setFullUi } from '../../config/ui'
import { useDataViewModel } from '../../viewmodels/useDataViewModel'
import { AccountCard, DataCard, SyncCard } from '../components/DataSettings'
import { InjuriesCard } from '../components/InjuriesCard'
import { MODULE_ICON } from '../layout/AppLayout'
import { Card, ErrorBox, ModulePage } from '../components/ui'

export function SettingsPage() {
  const data = useDataViewModel()
  return (
    <ModulePage module="settings" icon={MODULE_ICON.settings(16)} subtitle="Compte, antécédents, sauvegarde, synchronisation et affichage.">
      <ErrorBox error={data.error} />
      <AccountCard />
      <InjuriesCard />
      {data.available && data.info && <DataCard data={data} />}
      <SyncCard />
      {UI_LITE_AVAILABLE && (
        <Card title={<span className="row"><LayoutGrid size={16} /> Affichage</span>}
          sub={UI_LITE ? 'Version mobile allégée : saisie et jour J. Analyse, programme et imports passent sur le client bureau.' : 'Tous les modules sont affichés (transition).'}>
          <p className="faint" style={{ marginTop: 0 }}>
            {UI_LITE
              ? 'Pendant la transition vers le client bureau, tu peux réafficher les 8 modules (programme, récupération, progression, imports…).'
              : 'Reviens à la version allégée quand tu n’as plus besoin des écrans d’analyse sur ce téléphone.'}
          </p>
          <button className="btn" onClick={() => setFullUi(UI_LITE)}>{UI_LITE ? 'Afficher tous les modules' : 'Revenir à la version allégée'}</button>
        </Card>
      )}
    </ModulePage>
  )
}

import { LayoutGrid } from 'lucide-react'
import { UI_LITE, UI_LITE_AVAILABLE, setFullUi } from '../../config/ui'
import { useDataViewModel } from '../../viewmodels/useDataViewModel'
import { useAccountViewModel } from '../../viewmodels/useAccountViewModel'
import { AccountCard, DataCard, SyncCard } from '../components/DataSettings'
import { InjuriesCard } from '../components/InjuriesCard'
import { MODULE_ICON } from '../layout/AppLayout'
import { Card, ErrorBox, ModulePage } from '../components/ui'

export function SettingsPage() {
  const data = useDataViewModel()
  const account = useAccountViewModel()
  return (
    <ModulePage module="settings" icon={MODULE_ICON.settings(16)} subtitle={UI_LITE ? undefined : 'Compte, antécédents, sauvegarde et affichage.'}>
      <ErrorBox error={data.error} />
      <AccountCard />
      {/* Sans compte disponible (version serveur), la synchro GitHub garde sa propre carte. */}
      {!account.available && <SyncCard />}
      <InjuriesCard />
      {data.available && data.info && <DataCard data={data} synced={account.signedIn} />}
      {UI_LITE_AVAILABLE && (
        <Card title={<span className="row"><LayoutGrid size={16} /> Affichage</span>}
          action={<button className="btn sm" onClick={() => setFullUi(UI_LITE)}>{UI_LITE ? 'Tous les modules' : 'Version allégée'}</button>}>
          <p className="faint" style={{ margin: 0 }}>
            {UI_LITE ? 'Version allégée : saisie et jour J. L’analyse et le programme sont sur le client bureau.' : 'Tous les modules sont affichés (transition).'}
          </p>
        </Card>
      )}
    </ModulePage>
  )
}

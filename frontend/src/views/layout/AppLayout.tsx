import { Activity, BedDouble, CalendarDays, Dumbbell, Goal, HeartPulse, LayoutDashboard, LineChart, Settings, Watch } from 'lucide-react'
import { useEffect, useState, type ReactNode } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { visibleModules, type ModuleKey } from '../../models/catalog'
import { UI_LITE } from '../../config/ui'
import { dataRepository, IS_LOCAL } from '../../services/repositories'
import { cssVars } from '../components/ui'
import { syncLabel, useSyncStatus } from '../../viewmodels/useSyncViewModel'

export const MODULE_ICON: Record<ModuleKey, (size?: number) => ReactNode> = {
  dashboard: (s = 18) => <LayoutDashboard size={s} />,
  goals: (s = 18) => <Goal size={s} />,
  program: (s = 18) => <CalendarDays size={s} />,
  sessions: (s = 18) => <Dumbbell size={s} />,
  recovery: (s = 18) => <HeartPulse size={s} />,
  sleep: (s = 18) => <BedDouble size={s} />,
  progress: (s = 18) => <LineChart size={s} />,
  watch: (s = 18) => <Watch size={s} />,
  settings: (s = 18) => <Settings size={s} />,
}

/**
 * Quand des données arrivent d'un autre appareil, on remonte l'écran courant pour que son
 * ViewModel recharge. Si une fenêtre de saisie est ouverte, on attend qu'elle se ferme.
 */
function useRemountKey() {
  const { dataVersion } = useSyncStatus()
  const [shown, setShown] = useState(dataVersion)
  useEffect(() => {
    if (dataVersion === shown) return
    const tryApply = () => { if (!document.querySelector('.modal-backdrop')) { setShown(dataVersion); return true } return false }
    if (tryApply()) return
    const t = setInterval(() => { if (tryApply()) clearInterval(t) }, 1000)
    return () => clearInterval(t)
  }, [dataVersion, shown])
  return shown
}

export function AppLayout() {
  const key = useRemountKey()
  const sync = useSyncStatus()
  const label = syncLabel(sync)
  const modules = visibleModules(UI_LITE, IS_LOCAL)
  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand"><span className="brand-logo"><Activity size={20} /></span>FootProg</div>
        {modules.map((m) => (
          <NavLink key={m.key} to={m.path} end={m.path === '/'} className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`} style={cssVars({ '--c': m.color })}>
            <span className="dot">{MODULE_ICON[m.key]()}</span>{m.label}
          </NavLink>
        ))}
        <div className="sidebar-foot">{IS_LOCAL ? (sync.state === 'off' ? dataRepository?.info().label : <span className="storage-pill" style={cssVars({ '--c': label.color })}><i />{label.text}</span>) : 'Serveur local (FastAPI + SQLite)'}</div>
      </aside>
      <main className="main" key={key}><Outlet /></main>
      <nav className="bottom-nav" aria-label="Navigation">
        {modules.map((m) => (
          <NavLink key={m.key} to={m.path} end={m.path === '/'} className={({ isActive }) => (isActive ? 'active' : '')} style={cssVars({ '--c': m.color })}>
            {MODULE_ICON[m.key](20)}{m.short}
          </NavLink>
        ))}
      </nav>
    </div>
  )
}

// Mode d'interface.
//  - « léger » : client mobile recentré sur la saisie et le jour J (4 onglets + Réglages).
//    Analyse, planification, création d'objectifs et imports montre vont sur le client bureau (Python).
//  - « complet » : les 8 modules. Pendant la transition, réactivable dans Réglages
//    tant que le client bureau n'a pas repris ces écrans.
const KEY = 'footprog.ui.full'
const forcedFull = () => { try { return localStorage.getItem(KEY) === '1' } catch { return false } }

export const UI_LITE = import.meta.env.VITE_UI === 'lite' && !forcedFull()
export const UI_LITE_AVAILABLE = import.meta.env.VITE_UI === 'lite'

export function setFullUi(full: boolean) {
  try { full ? localStorage.setItem(KEY, '1') : localStorage.removeItem(KEY) } catch { /* indisponible */ }
  window.location.hash = ''
  window.location.reload()
}

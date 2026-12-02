import { useState } from 'react'
import { accountAvailable, sendLoginCode, signOutAccount, syncNow, verifyLoginCode } from '../services/local/sync/syncEngine'
import { confirmDialog } from '../views/components/confirm'
import { useCommand } from './useResource'
import { useSyncStatus } from './useSyncViewModel'

/** Le compte (Supabase) est-il configuré dans cette version ? */
export const accountFeatureAvailable = () => accountAvailable()

/** Compte FootProg (Supabase) : connexion par code reçu par e-mail, sans mot de passe. */
export function useAccountViewModel() {
  const status = useSyncStatus()
  const cmd = useCommand()
  const [step, setStep] = useState<'email' | 'code'>('email')
  const [email, setEmail] = useState('')
  const [code, setCode] = useState('')
  const [info, setInfo] = useState<string | null>(null)

  return {
    available: accountAvailable(),
    signedIn: status.provider === 'supabase',
    account: status.account,
    status, step, email, code, info, busy: cmd.busy || status.state === 'syncing', error: cmd.error,
    setEmail, setCode: (v: string) => setCode(v.replace(/\D/g, '').slice(0, 8)),
    sendCode: () =>
      cmd.run(async () => {
        if (!/^\S+@\S+\.\S+$/.test(email.trim())) throw new Error('Adresse e-mail invalide')
        await sendLoginCode(email)
        setStep('code')
        setInfo(`Code envoyé à ${email.trim()}. Pense à regarder dans les indésirables.`)
      }),
    verify: () =>
      cmd.run(async () => {
        if (code.length < 6) throw new Error('Le code fait 6 chiffres')
        await verifyLoginCode(email, code)
        setStep('email'); setCode(''); setInfo(null)
      }),
    back: () => { setStep('email'); setCode(''); setInfo(null); cmd.clearError() },
    syncNow: () => cmd.run(syncNow),
    signOut: () =>
      cmd.run(async () => {
        if (await confirmDialog('Se déconnecter sur cet appareil ? Tes données restent ici et dans ton compte.', false)) await signOutAccount()
      }),
  }
}

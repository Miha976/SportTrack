/// <reference types="vite/client" />
interface ImportMetaEnv {
  readonly VITE_DATA?: 'local' | 'http'
  readonly VITE_UI?: 'lite' | 'full'
  readonly VITE_SUPABASE_URL?: string
  readonly VITE_SUPABASE_PUBLISHABLE_KEY?: string
}

/// <reference types="vite/client" />
interface ImportMetaEnv {
  readonly VITE_DATA?: 'local' | 'http'
  readonly VITE_UI?: 'lite' | 'full'
}

import { createContext, useContext } from 'react'
import type { Me } from './api/client'

/** Who's signed in and whether this is the hosted app. Local mode has no sign-in. */
export const AccountContext = createContext<{ me: Me; setMe: (me: Me) => void }>({
  me: { mode: 'local', signup_open: false, user: null },
  setMe: () => {},
})

export function useAccount() {
  return useContext(AccountContext)
}

export function useHosted() {
  return useContext(AccountContext).me.mode === 'hosted'
}

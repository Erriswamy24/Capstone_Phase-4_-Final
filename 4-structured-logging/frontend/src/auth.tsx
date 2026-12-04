import { createContext, useCallback, useContext, useState } from 'react'
import type { ReactNode } from 'react'
import { login } from './api'
import type { User } from './api'

type AuthState = { token: string; user: User }
type AuthContextValue = {
  auth: AuthState | null
  signIn: (username: string, password: string) => Promise<void>
  signOut: () => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [auth, setAuth] = useState<AuthState | null>(null)
  const signIn = useCallback(async (username: string, password: string) => {
    setAuth(await login(username, password))
  }, [])
  const signOut = useCallback(() => setAuth(null), [])
  return <AuthContext.Provider value={{ auth, signIn, signOut }}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext)
  if (!context) throw new Error('AuthProvider is missing.')
  return context
}

import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { authService, setToken, getToken } from '../services'

interface AuthState {
  token: string | null
  role: string | null
  email: string | null
  login: (email: string, password: string) => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setTok] = useState<string | null>(getToken())
  const [role, setRole] = useState<string | null>(null)
  const [email, setEmail] = useState<string | null>(null)

  useEffect(() => {
    if (token) {
      authService.me()
        .then((u) => { setRole(u.role); setEmail(u.email) })
        .catch(() => logout())
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const login = useCallback(async (userEmail: string, password: string) => {
    const data = await authService.login(userEmail, password)
    setToken(data.access_token)
    setTok(data.access_token)
    setRole(data.role)
    setEmail(data.email)
  }, [])

  const logout = useCallback(() => {
    setToken(null)
    setTok(null)
    setRole(null)
    setEmail(null)
  }, [])

  return (
    <AuthContext.Provider value={{ token, role, email, login, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}

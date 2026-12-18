import axios from 'axios'

export const API_BASE = import.meta.env.VITE_API_BASE || '/api/v1'

export const api = axios.create({ baseURL: API_BASE })

const TOKEN_KEY = 'uais_token'

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function setToken(token: string | null) {
  if (token) localStorage.setItem(TOKEN_KEY, token)
  else localStorage.removeItem(TOKEN_KEY)
}

api.interceptors.request.use((config) => {
  const token = getToken()
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

api.interceptors.response.use(
  (r) => r,
  (error) => {
    if (error.response?.status === 401 && window.location.pathname !== '/login') {
      setToken(null)
      window.location.href = '/login'
    }
    return Promise.reject(error)
  },
)

import React, { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'

export default function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [email, setEmail] = useState('admin@example.com')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      await login(email, password)
      navigate('/')
    } catch {
      setError('Invalid email or password')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-900">
      <form onSubmit={submit} className="w-96 rounded-2xl bg-white p-8 shadow-xl">
        <h1 className="text-xl font-semibold text-slate-800">Universal AI Support</h1>
        <p className="text-sm text-slate-500 mt-1 mb-6">Sign in to the support dashboard</p>
        <label className="block text-sm font-medium text-slate-600">Email</label>
        <input
          className="mt-1 mb-4 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 outline-none"
          value={email} onChange={(e) => setEmail(e.target.value)} type="email" required
        />
        <label className="block text-sm font-medium text-slate-600">Password</label>
        <input
          className="mt-1 mb-4 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 outline-none"
          value={password} onChange={(e) => setPassword(e.target.value)} type="password" required
        />
        {error && <p className="mb-3 text-sm text-red-600">{error}</p>}
        <button
          disabled={busy}
          className="w-full rounded-lg bg-brand-600 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-50"
        >
          {busy ? 'Signing in…' : 'Sign in'}
        </button>
        <p className="mt-4 text-xs text-slate-400">
          Default admin is seeded from ADMIN_EMAIL / ADMIN_PASSWORD (see .env.example).
        </p>
      </form>
    </div>
  )
}

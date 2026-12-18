import { useEffect, useState } from 'react'
import { api } from '../services/api'

export default function Settings() {
  const [mode, setMode] = useState<{ demo_mode: boolean; provider: string } | null>(null)

  useEffect(() => {
    api.get('/auth/mode').then((r) => setMode(r.data)).catch(() => {})
  }, [])

  return (
    <div className="space-y-6 max-w-3xl">
      <h1 className="text-2xl font-semibold text-slate-800">Settings</h1>

      <div className="rounded-xl bg-white p-5 shadow-sm border border-slate-200">
        <h3 className="text-sm font-semibold text-slate-700 mb-2">AI provider</h3>
        {mode ? (
          <p className="text-sm text-slate-600">
            Configured provider: <strong>{mode.provider}</strong>{' '}
            {mode.demo_mode
              ? '— running in demo mode. Set MISTRAL_API_KEY / OPENAI_API_KEY / GEMINI_API_KEY in the backend .env and restart to use live AI. Mock results are clearly labelled in every investigation.'
              : '— live AI is enabled.'}
          </p>
        ) : <p className="text-slate-400 text-sm">Loading…</p>}
      </div>

      <div className="rounded-xl bg-white p-5 shadow-sm border border-slate-200">
        <h3 className="text-sm font-semibold text-slate-700 mb-2">Roles</h3>
        <ul className="text-sm text-slate-600 list-disc list-inside space-y-1">
          <li><strong>admin</strong> — full control, user management, delete applications</li>
          <li><strong>analyst</strong> — manage applications, API keys and knowledge bases</li>
          <li><strong>viewer</strong> — read-only access</li>
        </ul>
      </div>

      <div className="rounded-xl bg-white p-5 shadow-sm border border-slate-200">
        <h3 className="text-sm font-semibold text-slate-700 mb-2">Security notes</h3>
        <ul className="text-sm text-slate-600 list-disc list-inside space-y-1">
          <li>API keys are stored only as keyed SHA-256 hashes and shown once at creation.</li>
          <li>Logs and uploaded documents are treated as untrusted: secrets are redacted and prompt injection is neutralized before any LLM call.</li>
          <li>Destructive actions proposed in solution plans are flagged and require explicit authorization.</li>
        </ul>
      </div>
    </div>
  )
}

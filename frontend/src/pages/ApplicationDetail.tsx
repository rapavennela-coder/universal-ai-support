import { useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { appService, knowledgeService } from '../services'
import type { Application, ApiKey, DocumentItem } from '../types'
import { StatusBadge } from '../components/ui'

export default function ApplicationDetail() {
  const { id } = useParams()
  const [app, setApp] = useState<Application | null>(null)
  const [docs, setDocs] = useState<DocumentItem[]>([])
  const [newKey, setNewKey] = useState<string | null>(null)
  const [error, setError] = useState('')
  const fileRef = useRef<HTMLInputElement>(null)

  const load = () => {
    if (!id) return
    appService.get(id).then(setApp).catch(() => setError('Not found'))
    knowledgeService.list(id).then((p) => setDocs(p.items)).catch(() => {})
  }
  useEffect(() => { load() /* eslint-disable-line react-hooks/exhaustive-deps */ }, [id])

  const generateKey = async () => {
    if (!id) return
    const created = await appService.createApiKey(id, 'dashboard')
    setNewKey(created.api_key)
    load()
  }

  const revoke = async (keyId: string) => {
    if (!id) return
    await appService.revokeApiKey(id, keyId)
    load()
  }

  const upload = async (file: File) => {
    if (!id) return
    await knowledgeService.upload(id, file)
    setTimeout(load, 800)
  }

  if (error) return <p className="text-red-600">{error}</p>
  if (!app) return <p className="text-slate-400">Loading…</p>

  return (
    <div className="space-y-6">
      <div>
        <Link to="/applications" className="text-sm text-brand-600 hover:underline">← Applications</Link>
        <div className="mt-1 flex items-center gap-3">
          <h1 className="text-2xl font-semibold text-slate-800">{app.name}</h1>
          <StatusBadge status={app.status} />
        </div>
        <p className="text-sm text-slate-500 mt-1">{app.app_type} · {app.environment} · rate limit {app.rate_limit_rpm} rpm</p>
      </div>

      <div className="grid md:grid-cols-2 gap-4">
        <section className="rounded-xl bg-white p-5 shadow-sm border border-slate-200">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-slate-700">API Keys</h3>
            <button onClick={generateKey} className="rounded-lg bg-brand-600 px-3 py-1.5 text-xs text-white hover:bg-brand-700">
              Generate key
            </button>
          </div>
          {newKey && (
            <div className="mb-3 rounded-lg bg-amber-50 border border-amber-200 p-3 text-xs">
              <p className="text-amber-700 font-medium">Copy this key now — it is shown only once:</p>
              <code className="mt-1 block break-all text-slate-700 select-all">{newKey}</code>
            </div>
          )}
          <table className="w-full text-sm">
            <tbody>
              {(app.api_keys ?? []).map((k: ApiKey) => (
                <tr key={k.id} className="border-t border-slate-100">
                  <td className="py-2 font-mono text-xs">{k.key_prefix}</td>
                  <td className="py-2"><StatusBadge status={k.status} /></td>
                  <td className="py-2 text-xs text-slate-400">{k.last_used_at ? new Date(k.last_used_at).toLocaleString() : 'never used'}</td>
                  <td className="py-2 text-right">
                    {k.status === 'active' && (
                      <button onClick={() => revoke(k.id)} className="text-xs text-red-600 hover:underline">Revoke</button>
                    )}
                  </td>
                </tr>
              ))}
              {(app.api_keys ?? []).length === 0 && <tr><td className="py-3 text-slate-400" colSpan={4}>No keys yet.</td></tr>}
            </tbody>
          </table>
        </section>

        <section className="rounded-xl bg-white p-5 shadow-sm border border-slate-200">
          <h3 className="text-sm font-semibold text-slate-700 mb-3">Knowledge base</h3>
          <input
            ref={fileRef} type="file" className="hidden"
            accept=".pdf,.docx,.txt,.md,.csv,.html,.xlsx"
            onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])}
          />
          <button onClick={() => fileRef.current?.click()} className="rounded-lg bg-slate-800 px-3 py-1.5 text-xs text-white hover:bg-slate-700">
            Upload document
          </button>
          <ul className="mt-3 space-y-2 text-sm">
            {docs.map((d) => (
              <li key={d.id} className="flex items-center justify-between border-t border-slate-100 pt-2">
                <span className="truncate">{d.filename}</span>
                <span className="flex items-center gap-2 text-xs text-slate-400">
                  {d.chunk_count} chunks <StatusBadge status={d.status} />
                </span>
              </li>
            ))}
            {docs.length === 0 && <li className="text-slate-400">No documents uploaded.</li>}
          </ul>
        </section>
      </div>

      <section className="rounded-xl bg-white p-5 shadow-sm border border-slate-200">
        <h3 className="text-sm font-semibold text-slate-700 mb-2">Integration</h3>
        <p className="text-sm text-slate-500">
          Point the SDK at <code className="bg-slate-100 rounded px-1">{window.location.origin.replace(':5173', ':8000')}/api/v1</code> and
          authenticate with the <code className="bg-slate-100 rounded px-1">X-API-Key</code> header. See the Integration Guide in <code>docs/</code>.
        </p>
      </section>
    </div>
  )
}

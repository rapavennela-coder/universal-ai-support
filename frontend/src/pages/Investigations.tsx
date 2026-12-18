import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { investigationService, appService } from '../services'
import type { Application, Investigation } from '../types'
import { StatusBadge, ConfidenceBar } from '../components/ui'

export default function Investigations() {
  const [items, setItems] = useState<Investigation[]>([])
  const [apps, setApps] = useState<Application[]>([])
  const [statusFilter, setStatusFilter] = useState('')

  useEffect(() => {
    appService.list().then((p) => setApps(p.items)).catch(() => {})
  }, [])

  useEffect(() => {
    const load = () =>
      investigationService
        .list({ status: statusFilter || undefined, page_size: 50 })
        .then((p) => setItems(p.items))
        .catch(() => {})
    load()
    const t = setInterval(load, 3000)
    return () => clearInterval(t)
  }, [statusFilter])

  const appName = (id: string) => apps.find((a) => a.id === id)?.name ?? id.slice(0, 8)
  const active = items.filter((i) => !['completed', 'failed'].includes(i.status))

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-slate-800">Investigations</h1>
        <select className="rounded-lg border border-slate-300 px-3 py-2 text-sm" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="">All statuses</option>
          {['queued', 'analyzing', 'completed', 'failed'].map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
      </div>

      {active.length > 0 && (
        <div className="rounded-xl border border-blue-200 bg-blue-50 p-4">
          <h3 className="text-sm font-semibold text-blue-700 mb-2">Active investigations ({active.length})</h3>
          <ul className="space-y-1 text-sm text-blue-700">
            {active.map((i) => (
              <li key={i.id}>
                <Link to={`/investigations/${i.id}`} className="hover:underline">
                  {appName(i.application_id)} — {i.problem_summary.slice(0, 60)}… ({i.status})
                </Link>
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="rounded-xl bg-white shadow-sm border border-slate-200 overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-slate-500 text-left">
            <tr>
              <th className="px-5 py-3">Application</th>
              <th className="px-5 py-3">Problem</th>
              <th className="px-5 py-3">Status</th>
              <th className="px-5 py-3">Confidence</th>
              <th className="px-5 py-3">Created</th>
              <th className="px-5 py-3" />
            </tr>
          </thead>
          <tbody>
            {items.map((i) => (
              <tr key={i.id} className="border-t border-slate-100 hover:bg-slate-50">
                <td className="px-5 py-3">{appName(i.application_id)}</td>
                <td className="px-5 py-3 max-w-xs truncate">{i.problem_summary}</td>
                <td className="px-5 py-3"><StatusBadge status={i.status} /></td>
                <td className="px-5 py-3">{i.status === 'completed' ? <ConfidenceBar value={i.confidence} /> : '—'}</td>
                <td className="px-5 py-3 text-slate-400">{new Date(i.created_at).toLocaleString()}</td>
                <td className="px-5 py-3 text-right">
                  <Link to={`/investigations/${i.id}`} className="text-brand-600 hover:underline">View</Link>
                </td>
              </tr>
            ))}
            {items.length === 0 && (
              <tr><td colSpan={6} className="px-5 py-8 text-center text-slate-400">No investigations yet.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}

import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { appService } from '../services'
import type { Application } from '../types'
import { StatusBadge } from '../components/ui'

const APP_TYPES = ['ecommerce', 'healthcare', 'banking', 'education', 'saas', 'inventory', 'crm', 'hr', 'project_management', 'other']

export default function Applications() {
  const [apps, setApps] = useState<Application[]>([])
  const [showForm, setShowForm] = useState(false)
  const [name, setName] = useState('')
  const [appType, setAppType] = useState('saas')
  const [description, setDescription] = useState('')
  const [environment, setEnvironment] = useState('production')

  const load = () => appService.list().then((p) => setApps(p.items)).catch(() => {})
  useEffect(() => { load() }, [])

  const create = async (e: React.FormEvent) => {
    e.preventDefault()
    await appService.create({ name, app_type: appType, description, environment })
    setShowForm(false); setName(''); setDescription('')
    load()
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-slate-800">Registered Applications</h1>
        <button onClick={() => setShowForm(!showForm)} className="rounded-lg bg-brand-600 px-4 py-2 text-sm text-white hover:bg-brand-700">
          {showForm ? 'Cancel' : '+ Register application'}
        </button>
      </div>

      {showForm && (
        <form onSubmit={create} className="rounded-xl bg-white p-5 shadow-sm border border-slate-200 space-y-3 max-w-xl">
          <input className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" placeholder="Application name" value={name} onChange={(e) => setName(e.target.value)} required minLength={2} />
          <div className="grid grid-cols-2 gap-3">
            <select className="rounded-lg border border-slate-300 px-3 py-2 text-sm" value={appType} onChange={(e) => setAppType(e.target.value)}>
              {APP_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
            </select>
            <select className="rounded-lg border border-slate-300 px-3 py-2 text-sm" value={environment} onChange={(e) => setEnvironment(e.target.value)}>
              {['production', 'staging', 'development', 'qa'].map((env) => <option key={env} value={env}>{env}</option>)}
            </select>
          </div>
          <textarea className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" placeholder="Description" value={description} onChange={(e) => setDescription(e.target.value)} />
          <button className="rounded-lg bg-brand-600 px-4 py-2 text-sm text-white hover:bg-brand-700">Register</button>
        </form>
      )}

      <div className="rounded-xl bg-white shadow-sm border border-slate-200 overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-slate-500 text-left">
            <tr>
              <th className="px-5 py-3">Name</th>
              <th className="px-5 py-3">Type</th>
              <th className="px-5 py-3">Environment</th>
              <th className="px-5 py-3">Status</th>
              <th className="px-5 py-3">Docs</th>
              <th className="px-5 py-3">Investigations</th>
              <th className="px-5 py-3" />
            </tr>
          </thead>
          <tbody>
            {apps.map((app) => (
              <tr key={app.id} className="border-t border-slate-100 hover:bg-slate-50">
                <td className="px-5 py-3 font-medium text-slate-700">{app.name}</td>
                <td className="px-5 py-3">{app.app_type}</td>
                <td className="px-5 py-3">{app.environment}</td>
                <td className="px-5 py-3"><StatusBadge status={app.status} /></td>
                <td className="px-5 py-3">{app.document_count ?? '—'}</td>
                <td className="px-5 py-3">{app.investigation_count ?? '—'}</td>
                <td className="px-5 py-3 text-right">
                  <Link to={`/applications/${app.id}`} className="text-brand-600 hover:underline">Manage</Link>
                </td>
              </tr>
            ))}
            {apps.length === 0 && (
              <tr><td colSpan={7} className="px-5 py-8 text-center text-slate-400">No applications registered yet.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}

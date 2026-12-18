import { useEffect, useState } from 'react'
import {
  BarChart, Bar, LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid,
} from 'recharts'
import { analyticsService } from '../services'
import type { Overview } from '../types'
import { StatCard } from '../components/ui'

export default function Overview() {
  const [data, setData] = useState<Overview | null>(null)

  useEffect(() => { analyticsService.overview().then(setData).catch(() => {}) }, [])

  if (!data) return <p className="text-slate-400">Loading…</p>

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-slate-800">Overview</h1>
        {data.demo_mode && (
          <span className="rounded-full bg-amber-100 px-3 py-1 text-xs font-medium text-amber-700">
            Demo mode — set a provider API key for live AI
          </span>
        )}
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard label="Applications" value={data.total_applications} hint={`${data.active_applications} active`} />
        <StatCard label="Support requests" value={data.total_investigations} />
        <StatCard label="Completed" value={data.completed_investigations} hint={`${data.in_progress_investigations} in progress`} />
        <StatCard label="Failed" value={data.failed_investigations} />
        <StatCard label="Avg resolution" value={`${Math.round(data.avg_resolution_seconds)}s`} />
        <StatCard label="Documents" value={data.total_documents} hint={`${data.indexed_documents} indexed`} />
        <StatCard label="Active API keys" value={data.active_api_keys} />
      </div>

      <div className="grid md:grid-cols-2 gap-4">
        <div className="rounded-xl bg-white p-5 shadow-sm border border-slate-200">
          <h3 className="text-sm font-semibold text-slate-700 mb-3">Investigations — last 7 days</h3>
          <ResponsiveContainer width="100%" height={220}>
            <LineChart data={data.investigations_last_7d}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="date" tick={{ fontSize: 11 }} />
              <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
              <Tooltip />
              <Line type="monotone" dataKey="count" stroke="#4f6df5" strokeWidth={2} dot />
            </LineChart>
          </ResponsiveContainer>
        </div>
        <div className="rounded-xl bg-white p-5 shadow-sm border border-slate-200">
          <h3 className="text-sm font-semibold text-slate-700 mb-3">Top problem categories</h3>
          {data.top_categories.length === 0 ? (
            <p className="text-sm text-slate-400">No classified investigations yet.</p>
          ) : (
            <ResponsiveContainer width="100%" height={220}>
              <BarChart data={data.top_categories}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="category" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#4f6df5" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>
    </div>
  )
}

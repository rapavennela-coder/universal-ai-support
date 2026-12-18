export function StatusBadge({ status }: { status: string }) {
  const colors: Record<string, string> = {
    completed: 'bg-emerald-100 text-emerald-700',
    failed: 'bg-red-100 text-red-700',
    indexed: 'bg-emerald-100 text-emerald-700',
    active: 'bg-emerald-100 text-emerald-700',
    queued: 'bg-slate-200 text-slate-600',
    pending: 'bg-slate-200 text-slate-600',
    processing: 'bg-amber-100 text-amber-700',
    analyzing: 'bg-blue-100 text-blue-700',
    retrieving: 'bg-blue-100 text-blue-700',
    planning: 'bg-blue-100 text-blue-700',
    verifying: 'bg-blue-100 text-blue-700',
    classified: 'bg-blue-100 text-blue-700',
    validated: 'bg-blue-100 text-blue-700',
    revoked: 'bg-red-100 text-red-700',
    paused: 'bg-amber-100 text-amber-700',
    disabled: 'bg-red-100 text-red-700',
  }
  return (
    <span className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-medium ${colors[status] ?? 'bg-slate-200 text-slate-600'}`}>
      {status}
    </span>
  )
}

export function StatCard({ label, value, hint }: { label: string; value: string | number; hint?: string }) {
  return (
    <div className="rounded-xl bg-white p-5 shadow-sm border border-slate-200">
      <div className="text-sm text-slate-500">{label}</div>
      <div className="mt-1 text-3xl font-semibold text-slate-800">{value}</div>
      {hint && <div className="mt-1 text-xs text-slate-400">{hint}</div>}
    </div>
  )
}

export function ConfidenceBar({ value }: { value: number }) {
  const pct = Math.round(value * 100)
  const color = pct >= 70 ? 'bg-emerald-500' : pct >= 40 ? 'bg-amber-500' : 'bg-red-500'
  return (
    <div className="flex items-center gap-2">
      <div className="h-2 w-28 rounded-full bg-slate-200 overflow-hidden">
        <div className={`h-full ${color}`} style={{ width: `${pct}%` }} />
      </div>
      <span className="text-xs text-slate-500">{pct}%</span>
    </div>
  )
}

export function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="rounded-xl bg-white p-5 shadow-sm border border-slate-200">
      <h3 className="text-sm font-semibold text-slate-700 mb-3">{title}</h3>
      {children}
    </div>
  )
}

export function BulletList({ items, empty }: { items: string[]; empty?: string }) {
  if (!items?.length) return <p className="text-sm text-slate-400">{empty ?? '—'}</p>
  return (
    <ul className="list-disc list-inside space-y-1 text-sm text-slate-600">
      {items.map((item, i) => <li key={i}>{item}</li>)}
    </ul>
  )
}

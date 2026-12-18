import { useEffect, useState } from 'react'
import { feedbackService } from '../services'
import type { FeedbackItem } from '../types'

export default function Feedback() {
  const [items, setItems] = useState<FeedbackItem[]>([])

  useEffect(() => {
    feedbackService.list().then((p) => setItems(p.items)).catch(() => {})
  }, [])

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold text-slate-800">Feedback</h1>
      <div className="rounded-xl bg-white shadow-sm border border-slate-200 overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-slate-500 text-left">
            <tr>
              <th className="px-5 py-3">Investigation</th>
              <th className="px-5 py-3">Rating</th>
              <th className="px-5 py-3">Worked?</th>
              <th className="px-5 py-3">Comment</th>
              <th className="px-5 py-3">Date</th>
            </tr>
          </thead>
          <tbody>
            {items.map((f) => (
              <tr key={f.id} className="border-t border-slate-100">
                <td className="px-5 py-3 font-mono text-xs">{f.investigation_id.slice(0, 8)}…</td>
                <td className="px-5 py-3">{'★'.repeat(f.rating)}{'☆'.repeat(5 - f.rating)}</td>
                <td className="px-5 py-3">{f.resolution_worked === null ? '—' : f.resolution_worked ? '✅' : '❌'}</td>
                <td className="px-5 py-3 text-slate-500">{f.comment || '—'}</td>
                <td className="px-5 py-3 text-slate-400">{new Date(f.created_at).toLocaleString()}</td>
              </tr>
            ))}
            {items.length === 0 && (
              <tr><td colSpan={5} className="px-5 py-8 text-center text-slate-400">No feedback submitted yet.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}

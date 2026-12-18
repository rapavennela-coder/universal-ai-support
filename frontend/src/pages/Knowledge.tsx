import { useEffect, useRef, useState } from 'react'
import { knowledgeService, appService } from '../services'
import type { Application, DocumentItem } from '../types'
import { StatusBadge } from '../components/ui'

export default function Knowledge() {
  const [apps, setApps] = useState<Application[]>([])
  const [selected, setSelected] = useState<string>('')
  const [docs, setDocs] = useState<DocumentItem[]>([])
  const fileRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    appService.list().then((p) => {
      setApps(p.items)
      if (p.items.length) setSelected(p.items[0].id)
    }).catch(() => {})
  }, [])

  const load = (appId: string) => {
    if (appId) knowledgeService.list(appId).then((p) => setDocs(p.items)).catch(() => {})
    else setDocs([])
  }
  useEffect(() => { load(selected) }, [selected])

  const upload = async (file: File) => {
    if (!selected) return
    await knowledgeService.upload(selected, file)
    setTimeout(() => load(selected), 800)
  }

  const remove = async (id: string) => {
    await knowledgeService.remove(id)
    load(selected)
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-slate-800">Knowledge Base</h1>
        <div className="flex items-center gap-3">
          <select
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            value={selected} onChange={(e) => setSelected(e.target.value)}
          >
            <option value="">All applications</option>
            {apps.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
          </select>
          <input ref={fileRef} type="file" className="hidden" accept=".pdf,.docx,.txt,.md,.csv,.html,.xlsx"
            onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])} disabled={!selected} />
          <button
            onClick={() => fileRef.current?.click()}
            disabled={!selected}
            className="rounded-lg bg-brand-600 px-4 py-2 text-sm text-white hover:bg-brand-700 disabled:opacity-40"
          >
            Upload document
          </button>
        </div>
      </div>

      <div className="rounded-xl bg-white shadow-sm border border-slate-200 overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-slate-500 text-left">
            <tr>
              <th className="px-5 py-3">File</th>
              <th className="px-5 py-3">Type</th>
              <th className="px-5 py-3">Chunks</th>
              <th className="px-5 py-3">Status</th>
              <th className="px-5 py-3">Uploaded</th>
              <th className="px-5 py-3" />
            </tr>
          </thead>
          <tbody>
            {docs.map((d) => (
              <tr key={d.id} className="border-t border-slate-100 hover:bg-slate-50">
                <td className="px-5 py-3 font-medium text-slate-700">{d.filename}</td>
                <td className="px-5 py-3">{d.doc_type}</td>
                <td className="px-5 py-3">{d.chunk_count}</td>
                <td className="px-5 py-3"><StatusBadge status={d.status} /></td>
                <td className="px-5 py-3 text-slate-400">{new Date(d.created_at).toLocaleString()}</td>
                <td className="px-5 py-3 text-right">
                  <button onClick={() => remove(d.id)} className="text-xs text-red-600 hover:underline">Delete</button>
                </td>
              </tr>
            ))}
            {docs.length === 0 && (
              <tr><td colSpan={6} className="px-5 py-8 text-center text-slate-400">
                No documents{selected ? ' for this application' : ''}. PDF, DOCX, TXT, MD, CSV, HTML and XLSX are supported.
              </td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}

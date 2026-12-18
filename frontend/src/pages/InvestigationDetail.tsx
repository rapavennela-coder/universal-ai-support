import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { investigationService, feedbackService } from '../services'
import type { Investigation, InvestigationResult } from '../types'
import PipelineSteps from '../components/PipelineSteps'
import { BulletList, ConfidenceBar, Section, StatusBadge } from '../components/ui'

export default function InvestigationDetail() {
  const { id } = useParams()
  const [inv, setInv] = useState<Investigation | null>(null)
  const [sent, setSent] = useState(false)

  useEffect(() => {
    if (!id) return
    const load = () => investigationService.get(id).then(setInv).catch(() => {})
    load()
    const t = setInterval(() => {
      investigationService.get(id).then((data) => {
        setInv(data)
        if (['completed', 'failed'].includes(data.status)) clearInterval(t)
      }).catch(() => {})
    }, 2000)
    return () => clearInterval(t)
  }, [id])

  if (!inv) return <p className="text-slate-400">Loading…</p>
  const result: InvestigationResult | null = inv.result ?? null

  const rate = async (rating: number) => {
    if (!id) return
    await feedbackService.submit(id, rating, rating >= 4, `dashboard rating ${rating}`)
    setSent(true)
  }

  return (
    <div className="space-y-6">
      <div>
        <Link to="/investigations" className="text-sm text-brand-600 hover:underline">← Investigations</Link>
        <div className="mt-1 flex items-center gap-3">
          <h1 className="text-2xl font-semibold text-slate-800">Investigation</h1>
          <StatusBadge status={inv.status} />
          {result && <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${result.mode === 'mock' ? 'bg-amber-100 text-amber-700' : 'bg-emerald-100 text-emerald-700'}`}>{result.mode === 'mock' ? 'MOCK RESULT' : 'LIVE AI'}</span>}
        </div>
        <p className="mt-1 max-w-3xl text-sm text-slate-600">{inv.problem_summary}</p>
      </div>

      {inv.status === 'failed' && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">Investigation failed: {inv.error}</div>
      )}

      <div className="grid lg:grid-cols-3 gap-4">
        <Section title="Pipeline progress">
          <PipelineSteps steps={inv.steps} />
        </Section>

        {result ? (
          <div className="lg:col-span-2 space-y-4">
            <Section title="Root cause">
              <p className="text-sm text-slate-700">{result.root_cause}</p>
              <div className="mt-3 flex items-center gap-4 text-xs text-slate-500">
                <span>Root-cause confidence</span><ConfidenceBar value={result.root_cause_confidence} />
                <span>Overall</span><ConfidenceBar value={result.confidence} />
              </div>
            </Section>

            <div className="grid md:grid-cols-2 gap-4">
              <Section title="Verified facts">
                <BulletList items={result.facts} empty="No verified facts" />
              </Section>
              <Section title="Hypotheses (unverified)">
                <BulletList items={result.hypotheses} empty="No hypotheses" />
              </Section>
              <Section title="Symptoms">
                <BulletList items={result.symptoms} />
              </Section>
              <Section title="Missing information">
                <BulletList items={result.missing_information} empty="Nothing missing" />
              </Section>
            </div>

            <Section title="Recommended solution">
              <p className="text-sm text-slate-700 mb-3">{result.recommended_solution}</p>
              <div className="grid md:grid-cols-2 gap-4">
                <div>
                  <h4 className="text-xs font-semibold text-slate-500 mb-2">Implementation plan</h4>
                  <BulletList items={result.solution_steps} />
                </div>
                <div>
                  <h4 className="text-xs font-semibold text-slate-500 mb-2">Verification</h4>
                  <BulletList items={result.verification_steps} />
                </div>
              </div>
              {result.requires_authorization && (
                <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-700">
                  ⚠️ Some steps modify external systems and require explicit human authorization: {result.authorized_actions.join(', ')}
                </div>
              )}
            </Section>

            <Section title="Evidence & sources">
              {result.evidence.length === 0 ? (
                <p className="text-sm text-slate-400">No knowledge-base evidence was retrieved for this problem.</p>
              ) : (
                <ul className="space-y-3">
                  {result.evidence.map((e, i) => (
                    <li key={i} className="rounded-lg border border-slate-200 p-3">
                      <div className="text-xs text-slate-500">
                        {e.source}{e.page ? ` · page ${e.page}` : ''} · relevance {(e.score * 100).toFixed(0)}%
                      </div>
                      <p className="mt-1 text-sm text-slate-600">{e.excerpt}</p>
                    </li>
                  ))}
                </ul>
              )}
            </Section>

            <Section title="Prevention">
              <BulletList items={result.prevention} empty="No prevention notes" />
            </Section>

            <Section title="Was this helpful?">
              {sent ? (
                <p className="text-sm text-emerald-600">Thanks — feedback recorded.</p>
              ) : (
                <div className="flex gap-2">
                  {[1, 2, 3, 4, 5].map((n) => (
                    <button key={n} onClick={() => rate(n)} className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm hover:bg-slate-50">{n}★</button>
                  ))}
                </div>
              )}
            </Section>
          </div>
        ) : (
          <div className="lg:col-span-2">
            <Section title="Result">
              <p className="text-sm text-slate-400">
                {inv.status === 'failed' ? 'No result: the investigation failed.' : 'The result will appear here when the pipeline completes.'}
              </p>
            </Section>
          </div>
        )}
      </div>
    </div>
  )
}

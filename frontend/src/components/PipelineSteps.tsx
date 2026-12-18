import type { PipelineStep } from '../types'

const ORDER = ['done', 'running', 'pending', 'failed', 'skipped'] as const

export default function PipelineSteps({ steps }: { steps: PipelineStep[] }) {
  return (
    <ol className="space-y-2">
      {steps.map((step, i) => {
        const icon =
          step.status === 'done' ? '✅' :
          step.status === 'running' ? '⏳' :
          step.status === 'failed' ? '❌' : '⬜'
        return (
          <li key={i} className="flex items-start gap-3 text-sm">
            <span>{icon}</span>
            <div>
              <span className="font-medium text-slate-700">{i + 1}. {step.stage}</span>
              {step.detail && <div className="text-xs text-slate-400">{step.detail}</div>}
            </div>
          </li>
        )
      })}
    </ol>
  )
}

export function isAhead(a: PipelineStep['status'], b: PipelineStep['status']) {
  return ORDER.indexOf(a) < ORDER.indexOf(b)
}

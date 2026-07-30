import { Check, LoaderCircle } from 'lucide-react'
import type { TraceStep } from '../types'

const fallbackLabels: Record<string, string> = {
  route: 'Route',
  document: 'Read',
  extract: 'Extract',
  merge: 'Update',
  risk: 'Assess',
  completeness: 'Check',
  duplicates: 'Compare',
  finalize: 'Respond',
}

export function TraceBar({ trace }: { trace: TraceStep[] }) {
  if (!trace.length) return null

  return (
    <div className="trace-bar" aria-label="AI workflow progress" tabIndex={0}>
      {trace.map((step, index) => (
        <div className={`trace-step trace-step--${step.status ?? 'complete'}`} key={`${step.node}-${index}`}>
          <span className="trace-step__icon" aria-hidden="true">
            {step.status === 'running' ? (
              <LoaderCircle size={11} className="spin" />
            ) : (
              <Check size={10} />
            )}
          </span>
          <span>{step.label ?? fallbackLabels[step.node] ?? step.node}</span>
        </div>
      ))}
    </div>
  )
}

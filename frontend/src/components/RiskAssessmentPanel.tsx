import {
  AlertTriangle,
  CheckCircle2,
  ChevronRight,
  CircleHelp,
  CopyCheck,
  ShieldAlert,
  Sparkles,
} from 'lucide-react'
import type {
  CompletenessAssessment,
  DuplicateCandidate,
  RiskAssessment,
} from '../types'

interface RiskAssessmentPanelProps {
  assessment: RiskAssessment
  completeness: CompletenessAssessment
  duplicates: DuplicateCandidate[]
  hasComplaint: boolean
}

const humanize = (value?: string) =>
  value ? value.replaceAll('_', ' ').replace(/\b\w/g, (character) => character.toUpperCase()) : 'Pending'

function RecommendationList({
  title,
  items,
}: {
  title: string
  items?: string[]
}) {
  if (!items?.length) return null

  return (
    <details className="recommendation-list">
      <summary>
        <span>{title}</span>
        <ChevronRight size={15} aria-hidden="true" />
      </summary>
      <ul>
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </details>
  )
}

export function RiskAssessmentPanel({
  assessment,
  completeness,
  duplicates,
  hasComplaint,
}: RiskAssessmentPanelProps) {
  const severity = (assessment.severity ?? 'unknown').toLowerCase()
  const completenessScore = Math.min(100, Math.max(0, completeness.score ?? 0))

  if (!hasComplaint) {
    return (
      <section className="risk-empty" aria-labelledby="risk-heading">
        <div className="risk-empty__icon" aria-hidden="true">
          <ShieldAlert size={19} />
        </div>
        <div>
          <h2 id="risk-heading">AI Copilot Risk Assessment</h2>
          <p>Risk, completeness, and investigation guidance will appear after the first complaint is extracted.</p>
        </div>
      </section>
    )
  }

  return (
    <section className="risk-assessment" aria-labelledby="risk-heading">
      <div className="risk-assessment__header">
        <div>
          <span className="section-label">
            <Sparkles size={13} aria-hidden="true" />
            Provisional assessment
          </span>
          <h2 id="risk-heading">AI Copilot Risk Assessment</h2>
        </div>
        <span className={`severity-badge severity-badge--${severity}`}>
          {severity === 'critical' && <AlertTriangle size={14} aria-hidden="true" />}
          {humanize(severity)}
        </span>
      </div>

      {assessment.complaint_summary && (
        <div className="complaint-summary">
          <span>AI complaint summary</span>
          <p>{assessment.complaint_summary}</p>
        </div>
      )}

      <div className="risk-assessment__decision">
        <span>Recommended next action</span>
        <strong>{assessment.next_action ?? 'Route to QA for initial triage'}</strong>
      </div>

      <dl className="risk-matrix">
        <div>
          <dt>Patient / process impact</dt>
          <dd>{assessment.patient_impact ?? 'Needs review'}</dd>
        </div>
        <div>
          <dt>Likelihood / extent</dt>
          <dd>{assessment.likelihood ?? 'Unknown'}</dd>
        </div>
        <div>
          <dt>Detectability</dt>
          <dd>{assessment.detectability ?? 'Unknown'}</dd>
        </div>
        <div>
          <dt>Exposure status</dt>
          <dd>{assessment.exposure_status ?? 'Not established'}</dd>
        </div>
      </dl>

      {!!assessment.rationale?.length && (
        <div className="risk-rationale">
          <span>Why the copilot suggested this</span>
          <ul>
            {assessment.rationale.slice(0, 3).map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
        </div>
      )}

      <RecommendationList title="Immediate controls" items={assessment.immediate_controls} />
      <RecommendationList title="Root-cause hypotheses" items={assessment.root_cause_hypotheses} />
      <RecommendationList title="CAPA recommendations" items={assessment.capa_recommendations} />

      <div className="assessment-grid">
        <div className="completeness">
          <div className="completeness__title">
            <div>
              <CheckCircle2 size={15} aria-hidden="true" />
              <span>Complaint completeness</span>
            </div>
            <strong>{Math.round(completenessScore)}%</strong>
          </div>
          <div
            className="progress-track"
            role="progressbar"
            aria-label="Complaint completeness"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={Math.round(completenessScore)}
          >
            <span style={{ width: `${completenessScore}%` }} />
          </div>
          {!!completeness.missing_fields?.length && (
            <p>
              Missing: {completeness.missing_fields.slice(0, 3).map(humanize).join(', ')}
              {completeness.missing_fields.length > 3 ? ` +${completeness.missing_fields.length - 3}` : ''}
            </p>
          )}
          {!!completeness.questions?.length && (
            <details>
              <summary>
                <CircleHelp size={14} aria-hidden="true" />
                Suggested follow-up
              </summary>
              <p>{completeness.questions[0]}</p>
            </details>
          )}
        </div>

        <div className="duplicate-check">
          <div>
            <CopyCheck size={15} aria-hidden="true" />
            <span>Duplicate check</span>
          </div>
          {duplicates.length ? (
            <p>
              <strong>{duplicates[0].complaint_number}</strong> is a {Math.round(duplicates[0].similarity * 100)}%
              match. {duplicates[0].reason}
            </p>
          ) : (
            <p>No likely duplicate found in saved complaints.</p>
          )}
        </div>
      </div>

      <div className="risk-disclaimer">
        <ShieldAlert size={14} aria-hidden="true" />
        AI recommendation only. QA, Pharmacovigilance, and Regulatory Affairs retain decision authority.
      </div>
    </section>
  )
}

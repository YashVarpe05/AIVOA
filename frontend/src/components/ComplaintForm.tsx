import { Bot, CheckCircle2, FileCheck2, LockKeyhole, Save } from 'lucide-react'
import type {
  ComplaintRecord,
  CompletenessAssessment,
  DuplicateCandidate,
  RiskAssessment,
} from '../types'
import {
  AdditionalIntakeDetails,
  DefectAnalysisSection,
  FacilityImpactSection,
  OriginCustomerSection,
  ProductBatchSection,
} from './ComplaintSections'
import { RiskAssessmentPanel } from './RiskAssessmentPanel'

interface ComplaintFormProps {
  complaint: ComplaintRecord
  assessment: RiskAssessment
  completeness: CompletenessAssessment
  duplicates: DuplicateCandidate[]
  changedFields: string[]
  isProcessing: boolean
  canCommit: boolean
  isSaving: boolean
  savedNotice?: string
  onCommit: () => void
}

export function ComplaintForm({
  complaint,
  assessment,
  completeness,
  duplicates,
  changedFields,
  isProcessing,
  canCommit,
  isSaving,
  savedNotice,
  onCommit,
}: ComplaintFormProps) {
  const hasComplaint = Boolean(
    complaint.product_name ||
      complaint.customer_name ||
      complaint.complaint_description,
  )

  return (
    <section className="record-pane" aria-label="Customer complaint record" aria-busy={isProcessing}>
      <div className="record-pane__notice">
        <span className="record-pane__notice-icon" aria-hidden="true">
          <Bot size={17} />
        </span>
        <div>
          <strong>AI-managed record</strong>
          <p>
            Use the copilot to add or correct information. Fields remain read-only to
            preserve the audit trail.
          </p>
        </div>
        <span className="record-pane__locked">
          <LockKeyhole size={13} aria-hidden="true" />
          Controlled
        </span>
      </div>

      <form className="complaint-form" onSubmit={(event) => event.preventDefault()}>
        <OriginCustomerSection complaint={complaint} changedFields={changedFields} />
        <ProductBatchSection complaint={complaint} changedFields={changedFields} />
        <FacilityImpactSection complaint={complaint} changedFields={changedFields} />
        <DefectAnalysisSection complaint={complaint} changedFields={changedFields} />
        <AdditionalIntakeDetails complaint={complaint} changedFields={changedFields} />

        <RiskAssessmentPanel
          assessment={assessment}
          completeness={completeness}
          duplicates={duplicates}
          hasComplaint={hasComplaint}
        />

        <button
          className="commit-button"
          type="button"
          onClick={onCommit}
          disabled={!canCommit || isSaving || isProcessing || Boolean(savedNotice)}
        >
          {savedNotice ? (
            <CheckCircle2 size={17} aria-hidden="true" />
          ) : (
            <Save size={17} aria-hidden="true" />
          )}
          <span>
            {isSaving
                ? 'Committing complaint…'
                : savedNotice
                ? 'Draft committed — QA review required'
                : 'Commit to QMS Ledger'}
          </span>
        </button>

        <div className="record-pane__footer">
          <FileCheck2 size={16} aria-hidden="true" />
          <p>
            This is an AI-prepared draft. A qualified Quality Unit reviewer must verify
            the source evidence, risk assessment, and disposition before approval.
          </p>
        </div>
      </form>
    </section>
  )
}

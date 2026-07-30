import { Check, RotateCcw } from 'lucide-react'
import { BrandMark } from './BrandMark'

interface WorkspaceHeaderProps {
  complaintNumber?: string
  hasComplaint: boolean
  isProcessing: boolean
  savedNotice?: string
  onReset: () => void
}

export function WorkspaceHeader({
  complaintNumber,
  hasComplaint,
  isProcessing,
  savedNotice,
  onReset,
}: WorkspaceHeaderProps) {
  const status = savedNotice
    ? 'Draft saved'
    : hasComplaint
      ? 'Ready to commit'
      : 'Pending triage'

  return (
    <header className="workspace-header">
      <div className="workspace-header__brand">
        <BrandMark />
      </div>
      <div className="workspace-header__identity">
        <div>
          <div className="workspace-header__title-row">
            <h1>Log Customer Complaint</h1>
            <span
              className={`status-badge${hasComplaint ? ' status-badge--open' : ''}${savedNotice ? ' status-badge--saved' : ''}`}
            >
              {status}
            </span>
          </div>
          <p>
            {complaintNumber
              ? `${complaintNumber} · API & FDF Quality Assurance Module`
              : 'API & FDF Quality Assurance Module'}
          </p>
        </div>
      </div>
      <div className="workspace-header__actions">
        {savedNotice && (
          <span className="saved-notice" role="status">
            <Check size={15} aria-hidden="true" />
            Saved
          </span>
        )}
        <button
          className="button button--secondary"
          type="button"
          aria-label="Start over"
          title="Start over"
          onClick={onReset}
          disabled={isProcessing}
        >
          <RotateCcw size={16} aria-hidden="true" />
          <span>Start over</span>
        </button>
      </div>
    </header>
  )
}

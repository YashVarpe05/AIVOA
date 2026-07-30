import { Bot, FileText } from 'lucide-react'
import { useEffect } from 'react'
import { useAppDispatch, useAppSelector } from './app/hooks'
import { ComplaintForm } from './components/ComplaintForm'
import { CopilotPanel } from './components/CopilotPanel'
import { WorkspaceHeader } from './components/WorkspaceHeader'
import {
  addUserMessage,
  checkApiHealth,
  clearChangedFields,
  clearError,
  persistComplaint,
  resetWorkspace,
  setActiveTab,
  submitDocument,
  submitPrompt,
} from './features/complaint/complaintSlice'
import './App.css'

function App() {
  const dispatch = useAppDispatch()
  const state = useAppSelector((root) => root.complaint)
  const hasComplaint = Boolean(
    state.complaint.product_name ||
      state.complaint.customer_name ||
      state.complaint.complaint_description,
  )

  useEffect(() => {
    dispatch(checkApiHealth())
  }, [dispatch])

  useEffect(() => {
    if (!state.changedFields.length) return
    const timeout = window.setTimeout(() => dispatch(clearChangedFields()), 2600)
    return () => window.clearTimeout(timeout)
  }, [dispatch, state.changedFields])

  const handleSend = (message: string) => {
    dispatch(addUserMessage(message))
    dispatch(submitPrompt({ message, sessionId: state.sessionId }))
  }

  const handleUpload = (file: File) => {
    dispatch(
      addUserMessage(
        'Please extract this complaint document and update the record.',
        file.name,
      ),
    )
    dispatch(submitDocument({ file, sessionId: state.sessionId }))
  }

  const handleSave = () => {
    if (state.sessionId) dispatch(persistComplaint(state.sessionId))
  }

  return (
    <div className="app-shell">
      <div className="workspace">
        <WorkspaceHeader
          complaintNumber={state.complaint.complaint_number}
          hasComplaint={hasComplaint}
          isProcessing={state.isProcessing}
          savedNotice={state.savedNotice}
          onReset={() => dispatch(resetWorkspace())}
        />

        <nav aria-label="Complaint workspace views">
          <div className="mobile-tabs" role="tablist" aria-label="Complaint workspace">
            <button
              role="tab"
              type="button"
              aria-selected={state.activeTab === 'record'}
              className={state.activeTab === 'record' ? 'is-active' : ''}
              onClick={() => dispatch(setActiveTab('record'))}
            >
              <FileText size={16} aria-hidden="true" />
              Complaint record
            </button>
            <button
              role="tab"
              type="button"
              aria-selected={state.activeTab === 'copilot'}
              className={state.activeTab === 'copilot' ? 'is-active' : ''}
              onClick={() => dispatch(setActiveTab('copilot'))}
            >
              <Bot size={16} aria-hidden="true" />
              AI Copilot
              {state.isProcessing && <i aria-label="Processing" />}
            </button>
          </div>
        </nav>

        <main
          className={`workspace-body workspace-body--${state.activeTab}`}
          aria-label="Complaint workspace"
        >
          <ComplaintForm
            complaint={state.complaint}
            assessment={state.assessment}
            completeness={state.completeness}
            duplicates={state.duplicates}
            changedFields={state.changedFields}
            isProcessing={state.isProcessing}
            canCommit={hasComplaint && Boolean(state.sessionId)}
            isSaving={state.isSaving}
            savedNotice={state.savedNotice}
            onCommit={handleSave}
          />
          <CopilotPanel
            messages={state.messages}
            trace={state.trace}
            mode={state.mode}
            model={state.model}
            isProcessing={state.isProcessing}
            error={state.error}
            onSend={handleSend}
            onUpload={handleUpload}
            onDismissError={() => dispatch(clearError())}
          />
        </main>
      </div>
    </div>
  )
}

export default App

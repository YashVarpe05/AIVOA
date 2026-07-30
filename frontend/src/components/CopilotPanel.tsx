import { AlertCircle, FlaskConical, X } from 'lucide-react'
import type { ChatMessage, TraceStep } from '../types'
import { ChatComposer } from './ChatComposer'
import { MessageList } from './MessageList'
import { TraceBar } from './TraceBar'

interface CopilotPanelProps {
  messages: ChatMessage[]
  trace: TraceStep[]
  mode: string
  model?: string
  isProcessing: boolean
  error?: string
  onSend: (message: string) => void
  onUpload: (file: File) => void
  onDismissError: () => void
}

export function CopilotPanel({
  messages,
  trace,
  mode,
  model,
  isProcessing,
  error,
  onSend,
  onUpload,
  onDismissError,
}: CopilotPanelProps) {
  const modeClass = mode.toLowerCase().replaceAll(' ', '-')
  const modelLabel = model?.includes('llama-3.3')
    ? 'Llama 3.3 70B'
    : model?.includes('gpt-oss-120b')
      ? 'GPT-OSS 120B'
      : model

  return (
    <aside className="copilot-pane" aria-label="AIVOA Copilot">
      <header className="copilot-header">
        <div className="copilot-header__icon" aria-hidden="true">
          <FlaskConical size={18} />
        </div>
        <div>
          <h2>AIVOA Copilot</h2>
          <p>Drop complaint files or paste text below.</p>
        </div>
        <span
          className={`model-badge model-badge--${modeClass}`}
          title={model ?? `${mode} extraction mode`}
        >
          <i aria-hidden="true" />
          {modelLabel && mode === 'Groq' ? `${mode} · ${modelLabel}` : mode}
        </span>
      </header>

      <div className="copilot-scroll">
        <div className="conversation-heading">
          <span>Conversation</span>
          <span>{messages.length - 1 > 0 ? `${messages.length - 1} updates` : 'New intake'}</span>
        </div>

        <MessageList messages={messages} isProcessing={isProcessing} />
      </div>

      {error && (
        <div className="copilot-error" role="alert">
          <AlertCircle size={16} aria-hidden="true" />
          <span>{error}</span>
          <button type="button" aria-label="Dismiss error" onClick={onDismissError}>
            <X size={15} />
          </button>
        </div>
      )}

      <TraceBar trace={trace} />
      <ChatComposer
        disabled={isProcessing}
        hasConversation={messages.length > 1}
        onSend={onSend}
        onUpload={onUpload}
      />
    </aside>
  )
}

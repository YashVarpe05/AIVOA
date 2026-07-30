import { ArrowUp, FileUp, Paperclip, ShieldCheck, X } from 'lucide-react'
import {
  useRef,
  useState,
  type ChangeEvent,
  type DragEvent,
  type FormEvent,
  type KeyboardEvent,
} from 'react'

const MAX_FILE_SIZE = 10 * 1024 * 1024
const allowedExtensions = ['pdf', 'eml', 'txt']

interface ChatComposerProps {
  disabled: boolean
  hasConversation: boolean
  onSend: (message: string) => void
  onUpload: (file: File) => void
}

export function ChatComposer({
  disabled,
  hasConversation,
  onSend,
  onUpload,
}: ChatComposerProps) {
  const [value, setValue] = useState('')
  const [isDragging, setIsDragging] = useState(false)
  const [fileError, setFileError] = useState<string>()
  const fileInputRef = useRef<HTMLInputElement>(null)

  const submit = () => {
    const message = value.trim()
    if (!message || disabled) return
    onSend(message)
    setValue('')
  }

  const validateAndUpload = (file?: File) => {
    if (!file) return
    const extension = file.name.split('.').pop()?.toLowerCase() ?? ''
    if (!allowedExtensions.includes(extension)) {
      setFileError('Use a PDF, EML, or TXT file.')
      return
    }
    if (file.size > MAX_FILE_SIZE) {
      setFileError('The document is larger than 10 MB.')
      return
    }
    setFileError(undefined)
    onUpload(file)
  }

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault()
    submit()
  }

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault()
      submit()
    }
  }

  const handleFileChange = (event: ChangeEvent<HTMLInputElement>) => {
    validateAndUpload(event.target.files?.[0])
    event.target.value = ''
  }

  const handleDrop = (event: DragEvent<HTMLFormElement>) => {
    event.preventDefault()
    setIsDragging(false)
    validateAndUpload(event.dataTransfer.files?.[0])
  }

  return (
    <div className="composer-area">
      {!hasConversation && (
        <div className="prompt-suggestions" aria-label="Example prompts">
          <button
            type="button"
            onClick={() =>
              onSend(
                'Apollo Pharmacy reported discolored capsules in Amoxicillin Capsules 500 mg. Batch number AMX240602. Manufacturing date March 2026. Expiry date February 2028. Please log this complaint.',
              )
            }
            disabled={disabled}
          >
            Try an FDF complaint
          </button>
          <button
            type="button"
            onClick={() =>
              onSend(
                'Metformin Hydrochloride API, IP/BP grade, batch MFH260712A: black particulate matter was observed in one sealed 25 kg HDPE drum. No material was used and a sample is available.',
              )
            }
            disabled={disabled}
          >
            Try an API complaint
          </button>
        </div>
      )}

      {fileError && (
        <div className="inline-error" role="alert">
          <span>{fileError}</span>
          <button type="button" aria-label="Dismiss file error" onClick={() => setFileError(undefined)}>
            <X size={14} />
          </button>
        </div>
      )}

      <form
        className={`chat-composer${isDragging ? ' is-dragging' : ''}`}
        onSubmit={handleSubmit}
        onDragEnter={(event) => {
          event.preventDefault()
          setIsDragging(true)
        }}
        onDragOver={(event) => event.preventDefault()}
        onDragLeave={(event) => {
          if (event.currentTarget === event.target) setIsDragging(false)
        }}
        onDrop={handleDrop}
      >
        <input
          ref={fileInputRef}
          className="sr-only"
          type="file"
          accept=".pdf,.eml,.txt"
          aria-label="Complaint document"
          onChange={handleFileChange}
          tabIndex={-1}
        />
        <button
          className="composer-attachment"
          type="button"
          aria-label="Upload complaint document"
          title="Upload complaint document"
          onClick={() => fileInputRef.current?.click()}
          disabled={disabled}
        >
          <Paperclip size={18} aria-hidden="true" />
        </button>
        <textarea
          value={value}
          onChange={(event) => setValue(event.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Describe or correct the complaint…"
          aria-label="Message the complaint copilot"
          rows={1}
          disabled={disabled}
        />
        <button
          className="composer-send"
          type="submit"
          aria-label="Send message"
          disabled={disabled || !value.trim()}
        >
          <ArrowUp size={18} aria-hidden="true" />
        </button>
        {isDragging && (
          <div className="drop-overlay" aria-hidden="true">
            <FileUp size={22} />
            <span>Drop complaint document</span>
          </div>
        )}
      </form>
      <p className="composer-caption">
        <ShieldCheck size={12} aria-hidden="true" />
        PDF, EML or TXT · 10 MB max · Verify AI output before use
      </p>
      <p className="composer-powered">Powered by LangGraph</p>
    </div>
  )
}

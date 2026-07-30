import { Bot, Check, FileText, UserRound } from 'lucide-react'
import { useEffect, useRef } from 'react'
import type { ChatMessage } from '../types'

export function MessageList({
  messages,
  isProcessing,
}: {
  messages: ChatMessage[]
  isProcessing: boolean
}) {
  const listRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!listRef.current) return
    listRef.current.scrollTo({
      top: listRef.current.scrollHeight,
      behavior: 'smooth',
    })
  }, [messages, isProcessing])

  return (
    <div
      ref={listRef}
      className="message-list"
      aria-live="polite"
      aria-label="Copilot conversation"
      tabIndex={0}
    >
      {messages.map((message) => (
        <article className={`message message--${message.role}`} key={message.id}>
          <div className="message__avatar" aria-hidden="true">
            {message.role === 'assistant' ? <Bot size={16} /> : <UserRound size={15} />}
          </div>
          <div className="message__content">
            {message.attachment && (
              <span className="message__attachment">
                <FileText size={13} aria-hidden="true" />
                {message.attachment}
              </span>
            )}
            <p>{message.content}</p>
            {!!message.changes?.length && (
              <div className="message__changes">
                <span>
                  <Check size={12} aria-hidden="true" />
                  {message.changes.length} field{message.changes.length === 1 ? '' : 's'} updated
                </span>
                <ul>
                  {message.changes.slice(0, 4).map((change) => (
                    <li key={`${change.field}-${String(change.after)}`}>
                      {change.label ?? change.field.replaceAll('_', ' ')}
                    </li>
                  ))}
                  {message.changes.length > 4 && <li>+{message.changes.length - 4} more</li>}
                </ul>
              </div>
            )}
          </div>
        </article>
      ))}
      {isProcessing && (
        <article className="message message--assistant message--thinking">
          <div className="message__avatar" aria-hidden="true">
            <Bot size={16} />
          </div>
          <div className="message__content" role="status">
            <span className="thinking-dots" aria-hidden="true">
              <i />
              <i />
              <i />
            </span>
            <span className="sr-only">Copilot is analyzing the complaint.</span>
          </div>
        </article>
      )}
    </div>
  )
}

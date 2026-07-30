import { Bot, CalendarDays, Check, Minus } from 'lucide-react'
import type { FieldValue } from '../types'

interface RecordFieldProps {
  field: string
  label: string
  value: FieldValue
  placeholder?: string
  type?: 'text' | 'date' | 'textarea' | 'boolean'
  changed?: boolean
  wide?: boolean
}

const displayBoolean = (value: FieldValue) => {
  if (value === true) return 'Yes'
  if (value === false) return 'No'
  return ''
}

export function RecordField({
  field,
  label,
  value,
  placeholder = 'Waiting for copilot',
  type = 'text',
  changed = false,
  wide = false,
}: RecordFieldProps) {
  const displayValue = type === 'boolean' ? displayBoolean(value) : String(value ?? '')
  const className = [
    'record-field',
    wide ? 'record-field--wide' : '',
    changed ? 'is-updated' : '',
  ]
    .filter(Boolean)
    .join(' ')

  return (
    <div className={className} data-field={field}>
      <div className="record-field__label-row">
        <label htmlFor={`field-${field}`}>{label}</label>
        {changed && (
          <span className="record-field__updated" role="status">
            <Bot size={12} aria-hidden="true" />
            Updated
          </span>
        )}
      </div>
      <div className="record-field__control">
        {type === 'textarea' ? (
          <textarea
            id={`field-${field}`}
            value={displayValue}
            placeholder={placeholder}
            readOnly
            rows={4}
            aria-describedby={`field-${field}-source`}
          />
        ) : (
          <input
            id={`field-${field}`}
            value={displayValue}
            placeholder={placeholder}
            readOnly
            type="text"
            aria-describedby={`field-${field}-source`}
          />
        )}
        {type === 'date' && <CalendarDays className="record-field__icon" size={16} aria-hidden="true" />}
        {type === 'boolean' && displayValue && (
          <span className={`record-field__boolean record-field__boolean--${displayValue.toLowerCase()}`}>
            {displayValue === 'Yes' ? <Check size={14} /> : <Minus size={14} />}
          </span>
        )}
      </div>
      <span className="sr-only" id={`field-${field}-source`}>
        This field is managed by the AIVOA copilot.
      </span>
    </div>
  )
}

import type { ReactNode } from 'react'

interface FormSectionProps {
  number: string
  title: string
  description: string
  headingId: string
  children: ReactNode
}

export function FormSection({
  number,
  title,
  description,
  headingId,
  children,
}: FormSectionProps) {
  return (
    <section className="form-section" aria-labelledby={headingId}>
      <div className="form-section__heading">
        <span className="form-section__number" aria-hidden="true">
          {number}.
        </span>
        <div>
          <h2 id={headingId}>{title}</h2>
          <p>{description}</p>
        </div>
      </div>
      <div className="form-grid">{children}</div>
    </section>
  )
}

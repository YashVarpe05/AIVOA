import aivoaLogo from '../assets/aivoa-logo.png'

export function BrandMark({ compact = false }: { compact?: boolean }) {
  return (
    <div
      className={`brand-mark${compact ? ' brand-mark--compact' : ''}`}
      role="img"
      aria-label="AIVOA"
    >
      <img className="brand-mark__symbol" src={aivoaLogo} alt="" />
      {!compact && <span className="brand-mark__word">AIVOA</span>}
    </div>
  )
}

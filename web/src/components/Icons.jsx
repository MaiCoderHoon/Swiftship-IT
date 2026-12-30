// One small drawing per exception type, so a type can be spotted without a colour for each.
const PATHS = {
  sla_breach: 'M8 2.2a5.8 5.8 0 1 0 0 11.6A5.8 5.8 0 0 0 8 2.2M8 4.8V8l2.2 1.5',         // clock
  billing_overcharge: 'M3.5 2.2h9v11.6l-2.2-1.4L8 13.8l-2.3-1.4-2.2 1.4zM6 5.8h4M6 8.6h4', // bill
  stalled_shipment: 'M8 2.2a5.8 5.8 0 1 0 0 11.6A5.8 5.8 0 0 0 8 2.2M6.4 6v4M9.6 6v4',     // pause
  orphan_conflict: 'M2.8 6h10.4M2.8 10h10.4M10 2.8 6 13.2',                                // not equal
}

export function TypeIcon({ type, className = '' }) {
  return (
    <svg viewBox="0 0 16 16" aria-hidden="true" className={'size-4 shrink-0 ' + className}
      fill="none" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round">
      <path d={PATHS[type]} />
    </svg>
  )
}

export function Logo() {
  return (
    <svg viewBox="0 0 32 32" aria-hidden="true" className="size-8 shrink-0">
      <rect width="32" height="32" rx="8" className="fill-lime" />
      <path d="M7 12.5h18M7 19.5h18M20 6l-8 20" className="stroke-forest" strokeWidth="3" strokeLinecap="round" fill="none" />
    </svg>
  )
}

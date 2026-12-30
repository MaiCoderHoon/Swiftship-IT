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

// The SwiftShip S: one shape, and the same shape turned half way round. The paths match
// web/public/brand/, so change both together. The colours come from the caller.
export function Logo({ top = 'fill-forest', bottom = 'fill-forest', className = 'size-8' }) {
  return (
    <svg viewBox="0 0 64 64" aria-hidden="true" className={'shrink-0 ' + className}>
      <path className={top} d="M29.28 6L60.28 6L44.5 19.5L28 19.5L26.39 25.25L38.64 25.25L21.36 38.75L20.11 38.75L12.19 27.75L15.2 17Z" />
      <path className={bottom} d="M34.72 58L3.72 58L19.5 44.5L36 44.5L37.61 38.75L25.36 38.75L42.64 25.25L43.89 25.25L51.81 36.25L48.8 47Z" />
    </svg>
  )
}

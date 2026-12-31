// Money at risk per carrier. The rows come ready from the API, largest first, and follow the
// same filters as the headline figure.

export default function CarrierTotals({ rows }) {
  if (!rows.length) return null
  return (
    <section aria-labelledby="carrier-title" className="border-y border-line py-4">
      <h2 id="carrier-title" className="text-sm font-medium">At risk by carrier</h2>
      <dl className="mt-3 flex flex-wrap gap-x-10 gap-y-3">
        {rows.map((r) => (
          <div key={r.carrier}>
            <dt className="text-xs text-muted">{r.carrier}</dt>
            <dd className="text-lg font-medium tabular-nums">{r.at_risk}</dd>
            <dd className="text-xs text-muted">{r.count} {r.count === 1 ? 'exception' : 'exceptions'}</dd>
          </div>
        ))}
      </dl>
    </section>
  )
}

// KPIs from the brief. The breach rate shows both counts, overall and by tier, so the
// denominator is never hidden. Numbers come from the server; nothing is computed here.

export default function Kpis({ kpis }) {
  const b = kpis.breach_rate
  return (
    <section aria-label="Key figures" className="mt-4 grid grid-cols-2 gap-4 lg:grid-cols-4">
      <Kpi label="Total at risk" value={kpis.at_risk} />
      <Kpi label="SLA breach rate" value={b.rate}>
        <span className="text-xs text-muted">{b.late} late of {b.due} due</span>
        {b.by_tier && (b.by_tier.Enterprise || b.by_tier.Standard) && (
          <span className="mt-1 block text-xs text-muted">
            {b.by_tier.Enterprise && (
              <>Enterprise {b.by_tier.Enterprise.rate} ({b.by_tier.Enterprise.late}/{b.by_tier.Enterprise.due})</>
            )}
            {b.by_tier.Enterprise && b.by_tier.Standard && ' · '}
            {b.by_tier.Standard && (
              <>Standard {b.by_tier.Standard.rate} ({b.by_tier.Standard.late}/{b.by_tier.Standard.due})</>
            )}
          </span>
        )}
      </Kpi>
      <Kpi label="Overcharges found" value={kpis.overcharges.count}>
        <span className="text-xs text-muted">{kpis.overcharges.dollars} at risk</span>
      </Kpi>
      <Kpi label="Quarantined records" value={kpis.quarantined}>
        <span className="text-xs text-muted">Not affected by filters</span>
      </Kpi>
    </section>
  )
}

function Kpi({ label, value, children }) {
  return (
    <div className="rounded-xl border border-line bg-white p-4">
      <p className="text-xs uppercase tracking-wide text-muted">{label}</p>
      <p className="mt-1 text-2xl font-semibold tabular-nums">{value}</p>
      <div className="mt-1">{children}</div>
    </div>
  )
}

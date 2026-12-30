// Three money figures, kept separate as the brief requires: at risk, disputed, credited.
// Value exposed sits under "at risk" and is never added to it.

export default function MoneyCards({ money }) {
  return (
    <section aria-label="Money" className="grid grid-cols-1 gap-4 sm:grid-cols-3">
      <Card label="Money at risk" value={money.at_risk} accent>
        <span className="text-xs text-muted">Value exposed {money.value_exposed}</span>
      </Card>
      <Card label="Disputed" value={money.disputed}>
        <span className="text-xs text-muted">No dispute data yet</span>
      </Card>
      <Card label="Credited" value={money.credited}>
        <span className="text-xs text-muted">No dispute data yet</span>
      </Card>
    </section>
  )
}

function Card({ label, value, accent, children }) {
  return (
    <div className="rounded-xl border border-line bg-white p-5 shadow-sm">
      <p className="text-sm text-muted">{label}</p>
      <p className={'mt-1 text-3xl font-semibold tabular-nums ' + (accent ? 'text-risk' : 'text-ink')}>
        {value}
      </p>
      <p className="mt-2">{children}</p>
    </div>
  )
}

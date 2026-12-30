// The work queue, already sorted by money at risk on the server. Click a row to see the
// three systems side by side.

const TYPE_TONE = {
  sla_breach: 'bg-red-50 text-red-700',
  billing_overcharge: 'bg-amber-50 text-amber-700',
  stalled_shipment: 'bg-sky-50 text-sky-700',
  orphan_conflict: 'bg-violet-50 text-violet-700',
}

export default function WorkQueue({ queue, selectedId, onSelect }) {
  if (!queue.length) {
    return (
      <p className="mt-6 rounded-lg border border-line bg-white p-6 text-sm text-muted">
        No exceptions match these filters.
      </p>
    )
  }
  return (
    <div className="mt-4 overflow-x-auto rounded-xl border border-line bg-white">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-line text-xs uppercase tracking-wide text-muted">
          <tr>
            <th className="px-4 py-3">Type</th>
            <th className="px-4 py-3">Order</th>
            <th className="px-4 py-3">Carrier</th>
            <th className="px-4 py-3">Tier</th>
            <th className="px-4 py-3 text-right">At risk</th>
            <th className="px-4 py-3 text-right">Value exposed</th>
            <th className="px-4 py-3">What is wrong</th>
          </tr>
        </thead>
        <tbody>
          {queue.map((row) => (
            <tr
              key={row.id}
              onClick={() => onSelect(row.id)}
              tabIndex={0}
              role="button"
              aria-label={`Open ${row.order_id}`}
              onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onSelect(row.id) } }}
              className={
                'cursor-pointer border-b border-line/60 last:border-0 hover:bg-slate-50 ' +
                (selectedId === row.id ? 'bg-slate-100' : '')
              }
            >
              <td className="px-4 py-3">
                <span className={'rounded-full px-2 py-0.5 text-xs font-medium ' + (TYPE_TONE[row.type] || 'bg-slate-100 text-slate-700')}>
                  {row.type_label}
                </span>
              </td>
              <td className="px-4 py-3 font-medium">{row.order_id}</td>
              <td className="px-4 py-3">{row.carrier}</td>
              <td className="px-4 py-3">{row.tier || '—'}</td>
              <td className="px-4 py-3 text-right font-semibold tabular-nums text-risk">{row.at_risk}</td>
              <td className="px-4 py-3 text-right tabular-nums text-muted">{row.value_exposed}</td>
              <td className="px-4 py-3 text-muted">{row.detail}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

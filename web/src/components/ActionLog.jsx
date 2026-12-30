// The audit log: one row per Approve / Resolve / Escalate press, newest first.

export default function ActionLog({ actions, status }) {
  if (status.state === 'error') {
    return (
      <p className="mt-6 rounded-lg border border-line bg-white p-6 text-sm text-risk">
        Action log unavailable. {status.message}
      </p>
    )
  }
  if (!actions) return <p className="mt-6 text-sm text-muted">Loading the action log…</p>
  if (!actions.length) {
    return (
      <p className="mt-6 rounded-lg border border-line bg-white p-6 text-sm text-muted">
        No actions yet. Open an exception in the work queue and press Approve, Resolve or Escalate.
      </p>
    )
  }
  return (
    <div className="mt-4 overflow-x-auto rounded-xl border border-line bg-white">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-line text-xs uppercase tracking-wide text-muted">
          <tr>
            <th className="px-4 py-3">Time</th>
            <th className="px-4 py-3">Exception ID</th>
            <th className="px-4 py-3">Order</th>
            <th className="px-4 py-3">Issue</th>
            <th className="px-4 py-3">Action</th>
            <th className="px-4 py-3 text-right">Amount at risk</th>
            <th className="px-4 py-3 text-right">Value exposed</th>
            <th className="px-4 py-3">Data</th>
          </tr>
        </thead>
        <tbody>
          {actions.map((a) => (
            <tr key={a.id} className="border-b border-line/60 last:border-0">
              <td className="px-4 py-3 whitespace-nowrap">{a.time}</td>
              <td className="px-4 py-3 tabular-nums">{a.exception_id}</td>
              <td className="px-4 py-3 font-medium">{a.order_id}</td>
              <td className="px-4 py-3 text-muted">{a.reason}</td>
              <td className="px-4 py-3 font-medium capitalize">{a.action}</td>
              <td className="px-4 py-3 text-right font-semibold tabular-nums">{a.amount}</td>
              <td className="px-4 py-3 text-right tabular-nums text-muted">{a.value_exposed}</td>
              <td className="px-4 py-3 text-muted">{a.view}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

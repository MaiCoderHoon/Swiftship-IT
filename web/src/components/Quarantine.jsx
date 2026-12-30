// The rejected records with their exact reason and the raw record that was kept.

export default function Quarantine({ records, status }) {
  if (status.state === 'loading') {
    return <p className="mt-6 text-sm text-muted">Loading quarantine…</p>
  }
  if (status.state === 'error') {
    return (
      <p className="mt-6 rounded-lg border border-line bg-white p-6 text-sm text-risk">
        Quarantine unavailable. {status.message}
      </p>
    )
  }
  if (!records || !records.length) {
    return <p className="mt-6 rounded-lg border border-line bg-white p-6 text-sm text-muted">No quarantined records.</p>
  }
  return (
    <div className="mt-4 overflow-x-auto rounded-xl border border-line bg-white">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-line text-xs uppercase tracking-wide text-muted">
          <tr>
            <th className="px-4 py-3">Source</th>
            <th className="px-4 py-3">Reason</th>
            <th className="px-4 py-3">Raw record</th>
          </tr>
        </thead>
        <tbody>
          {records.map((r) => (
            <tr key={r.id} className="border-b border-line/60 align-top last:border-0">
              <td className="px-4 py-3 font-medium uppercase">{r.source}</td>
              <td className="px-4 py-3">
                <span className="rounded bg-red-50 px-2 py-0.5 text-xs font-medium text-red-700">
                  {r.reason_code}
                </span>
                <span className="mt-1 block text-xs text-muted">{r.reason}</span>
              </td>
              <td className="px-4 py-3">
                <code className="block whitespace-pre-wrap break-all text-xs text-slate-600">
                  {JSON.stringify(r.record)}
                </code>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

// The rejected records with their exact reason and the raw record that was kept. "Fix and
// replay" edits one and runs it through the same loader and rules, in the demo copy.
import { useState } from 'react'

export default function Quarantine({ records, status, busy, onReplay }) {
  const [editing, setEditing] = useState(null) // { key, values }

  if (status.state === 'error') {
    return (
      <p className="mt-6 rounded-lg border border-line bg-white p-6 text-sm text-risk">
        Quarantine unavailable. {status.message}
      </p>
    )
  }
  if (!records) return <p className="mt-6 text-sm text-muted">Loading quarantine…</p>
  if (!records.length) {
    return <p className="mt-6 rounded-lg border border-line bg-white p-6 text-sm text-muted">No quarantined records.</p>
  }

  const open = (r) => setEditing({
    key: r.record_hash,
    values: Object.fromEntries(r.fields.map((f) => [f.name, f.value])),
  })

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
                {r.fields && editing?.key !== r.record_hash && (
                  <button
                    type="button"
                    onClick={() => open(r)}
                    disabled={busy}
                    className="mt-2 rounded-lg border border-line bg-white px-3 py-1 text-xs font-medium hover:bg-slate-50"
                  >
                    Fix and replay
                  </button>
                )}
                {editing?.key === r.record_hash && (
                  <FixForm
                    record={r}
                    values={editing.values}
                    busy={busy}
                    onChange={(name, value) => setEditing({ ...editing, values: { ...editing.values, [name]: value } })}
                    onCancel={() => setEditing(null)}
                    onSubmit={async () => {
                      if (await onReplay(r, editing.values)) setEditing(null)
                    }}
                  />
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function FixForm({ record, values, busy, onChange, onCancel, onSubmit }) {
  return (
    <form className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); onSubmit() }}>
      {record.fields.map((f) => (
        <label key={f.name} className="flex flex-col gap-1">
          <span className="text-xs uppercase tracking-wide text-muted">{f.name}</span>
          <input
            value={values[f.name]}
            maxLength={200}
            onChange={(e) => onChange(f.name, e.target.value)}
            className="min-w-40 rounded-lg border border-line px-2 py-1 text-sm"
          />
        </label>
      ))}
      <div className="flex gap-2 sm:col-span-2">
        <button type="submit" disabled={busy} className="rounded-lg bg-ink px-3 py-1 text-sm font-medium text-white disabled:opacity-50">
          Replay
        </button>
        <button type="button" onClick={onCancel} className="rounded-lg border border-line px-3 py-1 text-sm text-muted">
          Cancel
        </button>
      </div>
    </form>
  )
}

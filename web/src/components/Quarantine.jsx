// The rejected records with their exact reason and the raw record that was kept. "Fix and
// replay" edits one and runs it through the same loader and rules, in the demo copy.
import { useEffect, useRef, useState } from 'react'
import { EASE_OUT, runMotion } from '../gsap.js'
import Notice from './Notice.jsx'

const SOURCES = { erp: 'ERP orders', tracking: 'Carrier tracking', invoice: 'Billing / invoices' }

export default function Quarantine({ records, status, busy, onReplay }) {
  const [editing, setEditing] = useState(null) // { key, values }
  const rootRef = useRef(null)

  useEffect(() => {
    if (!records?.length) return undefined
    return runMotion(rootRef.current, (gsap) => {
      gsap.from('[data-q-group]', {
        opacity: 0,
        y: 14,
        stagger: 0.08,
        duration: 0.4,
        ease: EASE_OUT,
        clearProps: 'transform',
      })
    })
  }, [records?.length])

  const open = (r) => setEditing({
    key: r.record_hash,
    values: Object.fromEntries(r.fields.map((f) => [f.name, f.value])),
  })

  return (
    <section ref={rootRef} aria-labelledby="quarantine-title">
      <h1 id="quarantine-title" className="text-2xl font-medium tracking-tight">Quarantine</h1>
      <p className="mt-1 max-w-2xl text-sm text-muted">
        Rows that could not be loaded, each with its exact reason. Nothing is dropped silently.
        Fixing one replays it through the same loader and rules, in the demo copy only.
      </p>

      <div className="mt-6">
        {status.state === 'error' && <Notice error title="Quarantine unavailable.">{status.message}</Notice>}
        {status.state !== 'error' && !records && <Notice title="Loading quarantine…" />}
        {status.state !== 'error' && records && !records.length && <Notice title="No quarantined records.">Every row that was read has been loaded.</Notice>}
      </div>

      {status.state !== 'error' && records && Object.entries(SOURCES).map(([source, label]) => {
        const rows = records.filter((r) => r.source === source)
        if (!rows.length) return null
        return (
          <section data-q-group key={source} aria-label={label} className="mb-10">
            <h2 className="flex justify-between rounded-lg bg-wash px-3 py-2.5 text-sm font-medium">
              {label}<span className="text-muted tabular-nums">{rows.length} {rows.length === 1 ? 'record' : 'records'}</span>
            </h2>
            <ul className="divide-y divide-line">
              {rows.map((r) => {
                const isOpen = editing?.key === r.record_hash
                return (
                  <li key={r.id} className={'grid gap-x-8 gap-y-3 px-3 py-4 lg:grid-cols-[17rem_1fr_auto] ' + (isOpen ? 'bg-wash/60' : '')}>
                    <div className="text-sm">
                      <p className="font-mono text-[13px] font-medium text-risk">{r.reason_code}</p>
                      {r.reason !== r.reason_code && <p className="mt-1 text-pretty">{r.reason.slice(r.reason_code.length + 1).trim()}</p>}
                    </div>
                    {isOpen ? (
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
                    ) : (
                      <>
                        <Raw record={r.record} />
                        {r.fields && (
                          <button type="button" onClick={() => open(r)} disabled={busy} className="btn justify-self-start self-start">Fix and replay</button>
                        )}
                      </>
                    )}
                  </li>
                )
              })}
            </ul>
          </section>
        )
      })}
    </section>
  )
}

// Each value is printed exactly as it was received, quotes included.
function Raw({ record }) {
  if (record === null || typeof record !== 'object') {
    return <code className="text-xs break-all">{JSON.stringify(record)}</code>
  }
  return (
    <dl className="flex flex-wrap content-start gap-x-5 gap-y-1.5 font-mono text-xs">
      {Object.entries(record).map(([name, value]) => (
        <div key={name} className="flex gap-1.5">
          <dt className="text-muted">{name}</dt>
          <dd className="break-all">{JSON.stringify(value)}</dd>
        </div>
      ))}
    </dl>
  )
}

function FixForm({ record, values, busy, onChange, onCancel, onSubmit }) {
  return (
    <form className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:col-span-2 xl:grid-cols-3" onSubmit={(e) => { e.preventDefault(); onSubmit() }}>
      {record.fields.map((f, i) => (
        <label key={f.name} className="flex flex-col gap-1">
          <span className="font-mono text-xs text-muted">{f.name}</span>
          <input
            autoFocus={i === 0}
            value={values[f.name]}
            maxLength={200}
            onChange={(e) => onChange(f.name, e.target.value)}
            className="rounded-lg border border-line-2 bg-panel px-2.5 py-2 text-sm"
          />
        </label>
      ))}
      <div className="flex gap-2 sm:col-span-full">
        <button type="submit" disabled={busy} className="btn btn-primary">{busy ? 'Replaying…' : 'Replay'}</button>
        <button type="button" onClick={onCancel} className="btn">Cancel</button>
      </div>
    </form>
  )
}

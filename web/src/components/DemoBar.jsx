// The demo controls. "Live" is the real data. "Demo" is a copy with the visitor changes applied.
// Every figure here arrives as text from the server.

const ROWS = [
  ['at_risk', 'At risk'],
  ['value_exposed', 'Value exposed'],
  ['exceptions', 'Exceptions'],
  ['quarantined', 'Quarantined'],
]

export default function DemoBar({ view, onView, demo, refreshing, result, busy, onFeed, onReset }) {
  return (
    <section aria-label="Demo" className="mb-6 rounded-xl border border-line bg-white p-4">
      <div className="flex flex-wrap items-center gap-3">
        <div className="flex overflow-hidden rounded-lg border border-line text-sm" role="group" aria-label="Data shown">
          {[['live', 'Live'], ['demo', 'Demo']].map(([key, label]) => (
            <button
              key={key}
              type="button"
              aria-pressed={view === key}
              onClick={() => onView(key)}
              className={'px-4 py-2 font-medium ' + (view === key ? 'bg-ink text-white' : 'text-muted hover:text-ink')}
            >
              {label}
            </button>
          ))}
        </div>
        <Button onClick={onFeed} disabled={busy}>Simulate dirty feed</Button>
        <Button onClick={onReset} disabled={busy}>Reset demo</Button>
        {busy && <span role="status" className="text-sm text-muted">Working…</span>}
      </div>
      <p className="mt-2 text-xs text-muted">
        {view === 'demo'
          ? 'Showing a demo copy, shared by everyone who opens this page. The real data is unchanged.'
          : 'Showing the real data. Demo changes never alter it.'}
      </p>

      {result && (
        <div className="mt-3" role="status">
          <p className={'text-sm font-medium ' + (result.error ? 'text-risk' : '')}>{result.title}</p>
          {result.before && <Compare left="Before" right="After" a={result.before} b={result.after} />}
        </div>
      )}

      {view === 'demo' && refreshing && <p className="mt-4 text-sm text-muted">Reading the demo copy…</p>}
      {view === 'demo' && !refreshing && demo && (
        <>
          <p className="mt-4 text-sm font-medium">Real data against the demo copy</p>
          <Compare left="Live" right="Demo" a={demo.live} b={demo.demo} />
          {demo.files.length > 0 && <Files files={demo.files} />}
        </>
      )}
    </section>
  )
}

function Button({ children, ...props }) {
  return (
    <button
      type="button"
      {...props}
      className="rounded-lg border border-line bg-white px-3 py-2 text-sm font-medium hover:bg-slate-50 disabled:opacity-50"
    >
      {children}
    </button>
  )
}

function Compare({ left, right, a, b }) {
  return (
    <div className="mt-2 overflow-x-auto">
      <table className="text-sm">
        <thead className="text-xs uppercase tracking-wide text-muted">
          <tr>
            <th className="py-1 pr-6 text-left" />
            <th className="py-1 pr-6 text-right">{left}</th>
            <th className="py-1 text-right">{right}</th>
          </tr>
        </thead>
        <tbody>
          {ROWS.map(([key, label]) => (
            <tr key={key}>
              <td className="py-0.5 pr-6 text-muted">{label}</td>
              <td className="py-0.5 pr-6 text-right tabular-nums">{a[key]}</td>
              <td className={'py-0.5 text-right tabular-nums ' + (a[key] !== b[key] ? 'font-semibold text-risk' : '')}>
                {b[key]}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function Files({ files }) {
  return (
    <div className="mt-4 overflow-x-auto">
      <p className="text-sm font-medium">Feed files: every row read is loaded, a duplicate or quarantined</p>
      <table className="mt-1 w-full text-left text-sm">
        <thead className="text-xs uppercase tracking-wide text-muted">
          <tr>
            <th className="py-1 pr-4">File</th>
            <th className="py-1 pr-4 text-right">Read</th>
            <th className="py-1 pr-4 text-right">Loaded</th>
            <th className="py-1 pr-4 text-right">Duplicate</th>
            <th className="py-1 pr-4 text-right">Quarantined</th>
            <th className="py-1">Columns</th>
          </tr>
        </thead>
        <tbody>
          {files.map((f) => (
            <tr key={f.file} className="border-t border-line/60 align-top">
              <td className="py-1 pr-4 whitespace-nowrap">{f.file}</td>
              <td className="py-1 pr-4 text-right tabular-nums">{f.rows_read}</td>
              <td className="py-1 pr-4 text-right tabular-nums">{f.inserted}</td>
              <td className="py-1 pr-4 text-right tabular-nums">{f.duplicate}</td>
              <td className="py-1 pr-4 text-right tabular-nums">{f.quarantined}</td>
              <td className="min-w-64 py-1 text-xs text-muted">{f.note || 'as expected'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

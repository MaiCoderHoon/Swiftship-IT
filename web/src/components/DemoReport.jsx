// What the last demo button did, and how the demo copy differs from the real data.
// Every figure arrives as text from the server.

const ROWS = [
  ['at_risk', 'At risk'],
  ['value_exposed', 'Value exposed'],
  ['exceptions', 'Exceptions'],
  ['quarantined', 'Quarantined'],
]

export default function DemoReport({ demo, result, onDismiss }) {
  if (!result && !demo) return null
  return (
    <section aria-label="Demo changes" className="mb-6 rounded-xl border border-line-2 bg-wash p-4 sm:p-5">
      {result && (
        <div role={result.error ? 'alert' : 'status'}>
          <div className="flex items-start justify-between gap-4">
            <p className={'font-medium ' + (result.error ? 'text-risk' : '')}>{result.title}</p>
            <button type="button" onClick={onDismiss} className="text-sm text-muted underline-offset-4 hover:text-ink hover:underline">
              Dismiss
            </button>
          </div>
          {result.before && <Compare left="before" right="after" a={result.before} b={result.after} />}
        </div>
      )}
      {demo && (
        <div className={result ? 'mt-4 border-t border-line-2 pt-4' : ''}>
          <p className="text-sm font-medium">Real data against the demo copy</p>
          <Compare left="live" right="demo" a={demo.live} b={demo.demo} />
          {demo.files.length > 0 && <Files files={demo.files} open={Boolean(result?.fed)} />}
        </div>
      )}
    </section>
  )
}

function Compare({ left, right, a, b }) {
  return (
    <dl className="mt-3 grid grid-cols-1 gap-x-8 gap-y-3 sm:grid-cols-2 xl:grid-cols-4">
      {ROWS.map(([key, label]) => (
        <div key={key}>
          <dt className="text-xs text-muted">{label}</dt>
          <dd className="mt-0.5 flex flex-wrap items-baseline gap-x-2 tabular-nums">
            <span className="text-sm text-muted"><span className="sr-only">{left} </span>{a[key]}</span>
            <span aria-hidden="true" className="text-muted">→</span>
            <span className={a[key] !== b[key] ? 'font-semibold' : 'text-muted'}>
              <span className="sr-only">{right} </span>{b[key]}
            </span>
          </dd>
        </div>
      ))}
    </dl>
  )
}

function Files({ files, open }) {
  return (
    <details className="mt-4 text-sm" open={open}>
      <summary className="font-medium">Feed files: every row is loaded, a duplicate or quarantined</summary>
      <div className="mt-2 overflow-x-auto rounded-lg border border-line bg-panel">
        <table className="w-full min-w-2xl">
          <thead className="bg-wash">
            <tr>
              <th className="th">File</th>
              {['Read', 'Loaded', 'Duplicate', 'Quarantined'].map((h) => <th key={h} className="th text-right">{h}</th>)}
              <th className="th">Columns</th>
            </tr>
          </thead>
          <tbody>
            {files.map((f) => (
              <tr key={f.file} className="border-t border-line align-top">
                <td className="td py-2 font-mono text-xs whitespace-nowrap">{f.file}</td>
                {[f.rows_read, f.inserted, f.duplicate, f.quarantined].map((n, i) => (
                  <td key={i} className="td py-2 text-right tabular-nums">{n}</td>
                ))}
                <td className="td min-w-64 py-2 text-xs text-muted">{f.note || 'as expected'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  )
}

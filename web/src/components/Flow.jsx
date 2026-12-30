// The money flow: 3 systems -> 4 exception types -> top 3 fixes. Bar sizes are weights
// from the server (layout only); the dollars shown are the server's own text.
import { motion } from 'motion/react'

const SYSTEM_TONE = {
  erp: 'bg-slate-100 text-slate-700',
  tracking: 'bg-sky-100 text-sky-700',
  invoice: 'bg-amber-100 text-amber-700',
}

export default function Flow({ flow }) {
  const systemLabel = Object.fromEntries(flow.systems.map((s) => [s.key, s.label]))

  return (
    <section aria-label="Flow of money" className="mt-10">
      <h2 className="text-lg font-semibold">Where the money flows</h2>
      <p className="text-sm text-muted">Three systems, four kinds of exception, the top three fixes by money at risk.</p>

      <div className="mt-4 grid grid-cols-1 gap-6 md:grid-cols-3">
        <div>
          <ColumnTitle>Systems</ColumnTitle>
          <div className="space-y-2">
            {flow.systems.map((s) => (
              <div key={s.key} className={'rounded-lg px-3 py-2 text-sm font-medium ' + SYSTEM_TONE[s.key]}>
                {s.label}
              </div>
            ))}
          </div>
        </div>

        <div>
          <ColumnTitle>Exception types</ColumnTitle>
          <div className="space-y-2">
            {flow.types.map((t) => (
              <div key={t.type} className="rounded-lg border border-line bg-white p-3">
                <div className="flex items-baseline justify-between">
                  <span className="text-sm font-medium">{t.label}</span>
                  <span className="text-sm tabular-nums text-risk">{t.at_risk}</span>
                </div>
                <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-100">
                  <motion.div
                    className="h-full rounded-full bg-risk/70"
                    initial={{ width: 0 }}
                    animate={{ width: `${t.weight}%` }}
                    transition={{ duration: 0.5 }}
                  />
                </div>
                <div className="mt-2 flex flex-wrap gap-1">
                  <span className="text-xs text-muted">{t.count} exceptions · reads</span>
                  {(flow.reads[t.type] || []).map((k) => (
                    <span key={k} className={'rounded px-1.5 text-xs ' + SYSTEM_TONE[k]}>{systemLabel[k]}</span>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>

        <div>
          <ColumnTitle>Top 3 fixes</ColumnTitle>
          <div className="space-y-2">
            {flow.fixes.length === 0 && (
              <p className="text-sm text-muted">No money at risk for these filters.</p>
            )}
            {flow.fixes.map((f) => (
              <div key={f.reason} className="rounded-lg border border-line bg-white p-3">
                <div className="flex items-baseline justify-between">
                  <span className="text-sm font-medium">{f.rank}. {f.label}</span>
                  <span className="text-sm tabular-nums text-risk">{f.at_risk}</span>
                </div>
                <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-100">
                  <motion.div
                    className="h-full rounded-full bg-emerald-500/70"
                    initial={{ width: 0 }}
                    animate={{ width: `${f.weight}%` }}
                    transition={{ duration: 0.5 }}
                  />
                </div>
                <span className="mt-2 block text-xs text-muted">across {f.orders} orders</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  )
}

function ColumnTitle({ children }) {
  return <p className="mb-2 text-xs uppercase tracking-wide text-muted">{children}</p>
}

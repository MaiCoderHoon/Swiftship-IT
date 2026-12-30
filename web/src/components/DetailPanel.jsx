// One exception, the three systems side by side. The server decides which fields disagree;
// this panel only paints the marked ones. On a phone the three columns stack.
import { useState } from 'react'
import { AnimatePresence, motion } from 'motion/react'

export default function DetailPanel({ open, detail, status, onClose, onAction }) {
  return (
    <AnimatePresence>
      {open && (
        <motion.div
          className="fixed inset-0 z-20 flex justify-end bg-black/30"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          onClick={onClose}
        >
          <motion.aside
            className="h-full w-full max-w-3xl overflow-y-auto bg-slate-50 shadow-xl"
            initial={{ x: '100%' }}
            animate={{ x: 0 }}
            exit={{ x: '100%' }}
            transition={{ type: 'tween', duration: 0.25 }}
            onClick={(e) => e.stopPropagation()}
            role="dialog"
            aria-label="Exception detail"
          >
            <div className="sticky top-0 flex items-start justify-between border-b border-line bg-white px-5 py-4">
              <div>
                {detail ? (
                  <>
                    <h2 className="text-lg font-semibold">{detail.order_id}</h2>
                    <p className="text-sm text-muted">{detail.type_label} — {detail.detail}</p>
                    <p className="mt-1 text-sm">
                      <span className="font-semibold text-risk">{detail.at_risk}</span>
                      <span className="text-muted"> at risk · value exposed {detail.value_exposed}</span>
                    </p>
                  </>
                ) : (
                  <h2 className="text-lg font-semibold">Exception detail</h2>
                )}
              </div>
              <button
                type="button"
                onClick={onClose}
                aria-label="Close"
                className="rounded-lg border border-line bg-white px-3 py-1 text-sm text-muted hover:text-ink"
              >
                Close
              </button>
            </div>

            <div className="p-5">
              {status.state === 'loading' && <p className="text-sm text-muted">Loading…</p>}
              {status.state === 'error' && (
                <p className="rounded-lg border border-line bg-white p-4 text-sm text-risk">{status.message}</p>
              )}
              {detail && (
                <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                  <ErpColumn erp={detail.erp} />
                  <TrackingColumn tracking={detail.tracking} />
                  <InvoiceColumn invoice={detail.invoice} />
                </div>
              )}
              {detail && (
                <p className="mt-4 text-xs text-muted">Highlighted fields are the ones that disagree across systems.</p>
              )}
              {detail && <Actions key={detail.id} detail={detail} onAction={onAction} />}
            </div>
          </motion.aside>
        </motion.div>
      )}
    </AnimatePresence>
  )
}

// Each press adds one row to the audit log. It does not change any figure.
function Actions({ detail, onAction }) {
  const [state, setState] = useState({ busy: false, message: '', error: false })

  const press = async (action) => {
    setState({ busy: true, message: 'Saving…', error: false })
    try {
      const saved = await onAction(detail.id, action)
      setState({ busy: false, message: `Logged: ${saved.action}, ${saved.amount} at risk.`, error: false })
    } catch (e) {
      setState({ busy: false, message: e.message, error: true })
    }
  }

  return (
    <div className="mt-4 rounded-xl border border-line bg-white p-4">
      <div className="flex flex-wrap gap-2">
        {[['approve', 'Approve'], ['resolve', 'Resolve'], ['escalate', 'Escalate']].map(([key, label]) => (
          <button
            key={key}
            type="button"
            disabled={state.busy}
            onClick={() => press(key)}
            className="rounded-lg border border-line bg-white px-4 py-2 text-sm font-medium hover:bg-slate-50 disabled:opacity-50"
          >
            {label}
          </button>
        ))}
      </div>
      <p role="status" className={'mt-2 text-xs ' + (state.error ? 'text-risk' : 'text-muted')}>
        {state.message || 'Saved to the action log. Money figures do not change.'}
      </p>
    </div>
  )
}

function Column({ title, present, emptyText, children }) {
  return (
    <div className="rounded-xl border border-line bg-white p-4">
      <h3 className="text-sm font-semibold">{title}</h3>
      {present ? <dl className="mt-3 space-y-2">{children}</dl>
        : <p className="mt-3 text-xs text-muted">{emptyText}</p>}
    </div>
  )
}

function Row({ label, value, mismatch }) {
  return (
    <div>
      <dt className="text-xs uppercase tracking-wide text-muted">{label}</dt>
      <dd className={'text-sm ' + (mismatch ? 'mismatch inline-block rounded px-1 font-medium' : '')}>{value}</dd>
    </div>
  )
}

function ErpColumn({ erp }) {
  return (
    <Column title={erp.title} present={erp.present} emptyText="No matching order in the ERP.">
      {erp.fields.map((f) => <Row key={f.label} label={f.label} value={f.value} mismatch={f.mismatch} />)}
    </Column>
  )
}

function TrackingColumn({ tracking }) {
  return (
    <Column title={tracking.title} present={tracking.present} emptyText={tracking.empty || 'No tracking events.'}>
      {tracking.events.map((e, i) => (
        <div key={i} className={'text-sm ' + (e.mismatch ? 'mismatch rounded px-1 font-medium' : '')}>
          <span className="font-medium">{e.status}</span>
          <span className="block text-xs text-muted">{e.time}</span>
        </div>
      ))}
    </Column>
  )
}

function InvoiceColumn({ invoice }) {
  return (
    <Column title={invoice.title} present={invoice.present} emptyText={invoice.empty || 'No invoices.'}>
      {invoice.invoices.map((inv) => (
        <div key={inv.invoice_id} className={'rounded px-1 text-sm ' + (inv.mismatch ? 'mismatch font-medium' : '')}>
          <span className="font-medium">{inv.invoice_id}</span>
          <span className="text-muted"> · {inv.kind}</span>
          <span className="block tabular-nums">{inv.amount}</span>
          <span className={'block text-xs ' + (inv.carrier_mismatch ? 'mismatch rounded px-1' : 'text-muted')}>
            {inv.carrier} · {inv.date}
          </span>
        </div>
      ))}
    </Column>
  )
}

// One exception, read in order: what happened, why it was flagged, what to do, and then the
// proof, which is the three systems side by side. The server decides which fields disagree;
// this panel only paints the marked ones. On a phone the three columns stack.
import { useEffect, useRef, useState } from 'react'
import { fetchDiagnosis } from '../api.js'
import { EASE_OUT, EASE_SNAPPY, runMotion } from '../gsap.js'
import Notice from './Notice.jsx'
import { TypeIcon } from './Icons.jsx'

export default function DetailPanel({ open, demo, row, detail, status, position, onStep, lastAction, onClose, onAction }) {
  const dialog = useRef(null)
  const contentRef = useRef(null)

  // The browser's own dialog keeps the focus inside, closes on Escape and gives the focus back.
  useEffect(() => {
    if (open && !dialog.current.open) {
      dialog.current.showModal()
      dialog.current.querySelector('[data-scroll]').focus() // so the arrow and page keys work at once
    }
    if (!open && dialog.current.open) dialog.current.close()
  }, [open])

  // Stagger the summary cards, the 3 system columns, and softly pulse mismatched fields once.
  useEffect(() => {
    if (!open || !detail) return undefined
    return runMotion(contentRef.current, (gsap) => {
      const tl = gsap.timeline({ defaults: { ease: EASE_OUT } })
      tl.from('[data-detail-summary] > div', {
        opacity: 0,
        y: 12,
        stagger: 0.06,
        duration: 0.35,
      })
      .from('[data-detail-cols] > section', {
        opacity: 0,
        y: 16,
        stagger: 0.07,
        duration: 0.4,
      }, '-=0.18')
      .fromTo('[data-detail-cols] .mismatch',
        { filter: 'brightness(0.94)' },
        { filter: 'brightness(1)', duration: 0.45, stagger: 0.04, ease: EASE_SNAPPY, repeat: 1, yoyo: true, clearProps: 'filter' },
        '-=0.15'
      )
    })
  }, [open, detail?.id])

  const head = detail || row // the queue row fills the header while the records load
  const step = (by) => { onStep(by); dialog.current.querySelector('[data-scroll]')?.scrollTo(0, 0) }
  const onKeyDown = (e) => {
    if (e.key === 'ArrowLeft' && position?.prev) step(-1)
    if (e.key === 'ArrowRight' && position?.next) step(1)
  }

  return (
    <dialog
      ref={dialog}
      onClose={onClose}
      onClick={(e) => { if (e.target === dialog.current) dialog.current.close() }}
      onKeyDown={onKeyDown}
      aria-label={head ? `Exception for ${head.order_id}` : 'Exception'}
      className="sheet m-0 ml-auto h-dvh max-h-none w-full max-w-5xl bg-panel p-0 text-ink sm:w-[94vw] sm:rounded-l-2xl"
    >
      {open && (
        <div className="flex h-full flex-col">
          <div className="flex items-center justify-between gap-3 border-b border-line px-5 py-3 sm:px-8">
            <div className="flex items-center gap-2 text-sm text-muted">
              {position && (
                <>
                  <button type="button" className="btn px-2.5 py-1" disabled={!position.prev} onClick={() => step(-1)} title="Previous (left arrow)" aria-label="Previous exception">←</button>
                  <button type="button" className="btn px-2.5 py-1" disabled={!position.next} onClick={() => step(1)} title="Next (right arrow)" aria-label="Next exception">→</button>
                  <span className="ml-1 tabular-nums">{position.at} of {position.of}</span>
                </>
              )}
            </div>
            <button type="button" className="btn py-1" onClick={() => dialog.current.close()}>Close</button>
          </div>

          <div data-scroll tabIndex={-1} className="flex-1 overflow-y-auto px-5 py-6 sm:px-8">
            {head && (
              <header className="flex flex-wrap items-start justify-between gap-x-10 gap-y-5">
                <div className="max-w-xl">
                  <p className="flex items-center gap-1.5 text-sm font-medium"><TypeIcon type={head.type} />{head.type_label}</p>
                  <h2 className="mt-1 font-mono text-3xl font-medium tracking-tight">{head.order_id}</h2>
                  <p className="mt-2 text-pretty">{head.detail}</p>
                </div>
                <dl className="flex gap-8">
                  <div>
                    <dt className="flex items-center gap-1.5 text-xs text-muted"><span aria-hidden="true" className="size-1.5 rounded-full bg-coral" />At risk</dt>
                    <dd className="text-3xl font-medium tracking-tight">{head.at_risk}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-muted">Value exposed</dt>
                    <dd className="text-3xl tracking-tight text-muted">{head.value_exposed}</dd>
                  </div>
                </dl>
              </header>
            )}

            {status.state === 'loading' && <p role="status" className="mt-8 text-sm text-muted">Reading the three records…</p>}
            {status.state === 'error' && <div className="mt-8"><Notice error title="These records could not be opened.">{status.message}</Notice></div>}

            {detail && (
              <div ref={contentRef}>
                <div data-detail-summary className="mt-7 grid gap-x-8 gap-y-5 rounded-xl bg-wash p-5 text-sm md:grid-cols-3">
                  <Answer title="Why it was flagged">{detail.rule}</Answer>
                  <Answer title="What the money is">{detail.money_basis}</Answer>
                  <Answer title="What to do"><span className="font-medium">{detail.fix}</span></Answer>
                </div>

                <Diagnosis key={`${detail.id}-${demo}`} id={detail.id} demo={demo} />

                <div className="mt-8 flex flex-wrap items-baseline justify-between gap-2">
                  <h3 className="font-medium">What each system says</h3>
                  <p className="text-xs text-muted"><span className="mismatch mr-1.5 inline-block rounded px-2 font-medium text-amber-ink">≠</span>marks the fields behind the flag</p>
                </div>
                <div data-detail-cols className="mt-3 grid divide-y divide-line rounded-xl border border-line-2 md:grid-cols-3 md:divide-x md:divide-y-0">
                  <ErpColumn erp={detail.erp} />
                  <TrackingColumn tracking={detail.tracking} />
                  <InvoiceColumn invoice={detail.invoice} />
                </div>
              </div>
            )}
          </div>

          {detail && <Actions key={detail.id} detail={detail} last={lastAction(detail)} onAction={onAction} />}
        </div>
      )}
    </dialog>
  )
}

function Answer({ title, children }) {
  return (
    <div>
      <h3 className="text-xs text-muted">{title}</h3>
      <p className="mt-1 text-pretty">{children}</p>
    </div>
  )
}

// Asked for separately, so the records never wait for the model. The server checks the text
// against the records and says who wrote it: "LLM" or "Template".
function Diagnosis({ id, demo }) {
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let live = true
    fetchDiagnosis(id, demo)
      .then((d) => { if (live) setResult(d) })
      .catch((e) => { if (live) setError(e.message) })
    return () => { live = false }
  }, [id, demo])

  return (
    <section className="mt-6 rounded-xl border border-line-2 p-5 text-sm">
      <div className="flex items-center gap-2">
        <h3 className="font-medium">Diagnosis</h3>
        {result && <span className="rounded bg-lime px-1.5 text-xs font-medium text-forest">{result.source}</span>}
      </div>
      <p role="status" className={'mt-2 text-pretty ' + (result ? '' : 'text-muted')}>
        {result ? result.text : error || 'Writing the diagnosis…'}
      </p>
    </section>
  )
}

// Each press adds one row to the audit log. It does not change any figure.
function Actions({ detail, last, onAction }) {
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
    <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line px-5 py-4 sm:px-8">
      <p role="status" className={'text-sm ' + (state.error ? 'text-risk' : state.message ? 'font-medium' : 'text-muted')}>
        {state.message || (last ? `Last logged: ${last.action}, ${last.time}.` : 'Saved to the action log. Money figures do not change.')}
      </p>
      <div className="flex gap-2">
        {[['approve', 'Approve'], ['resolve', 'Resolve'], ['escalate', 'Escalate']].map(([key, label]) => (
          <button key={key} type="button" disabled={state.busy} onClick={() => press(key)} className="btn btn-primary">{label}</button>
        ))}
      </div>
    </div>
  )
}

function Column({ title, children }) {
  return (
    <section className="p-4 sm:p-5">
      <h4 className="mb-3 text-sm font-medium">{title}</h4>
      {children}
    </section>
  )
}

const Empty = ({ children }) => <p className="text-sm text-muted first-letter:uppercase">{children}</p>
const Differs = () => <span className="font-medium text-amber-ink"><span aria-hidden="true">≠</span><span className="sr-only">disagrees</span></span>

function ErpColumn({ erp }) {
  return (
    <Column title={erp.title}>
      <dl className="-mx-2 text-sm">
        {erp.fields.map((f) => (
          <div key={f.label} className={'flex items-baseline justify-between gap-3 rounded px-2 py-1.5 ' + (f.mismatch ? 'mismatch' : '')}>
            <dt className={f.mismatch ? 'text-amber-ink' : 'text-muted'}>{f.label}</dt>
            <dd className="text-right tabular-nums">{f.mismatch && <Differs />} {f.value}</dd>
          </div>
        ))}
      </dl>
    </Column>
  )
}

function TrackingColumn({ tracking }) {
  return (
    <Column title={tracking.title}>
      {!tracking.present && <Empty>{tracking.empty || 'No tracking events.'}</Empty>}
      <ol className="-mx-2 text-sm">
        {tracking.events.map((e, i) => (
          <li key={i} className={'relative rounded py-1.5 pr-2 pl-8 before:absolute before:top-3 before:left-3 before:size-2 before:rounded-full ' +
            (e.mismatch ? 'mismatch before:bg-amber-2' : 'before:bg-line-2')}>
            <span className="flex justify-between font-medium">{e.status}{e.mismatch && <Differs />}</span>
            <span className={'block text-xs tabular-nums ' + (e.mismatch ? 'text-amber-ink' : 'text-muted')}>{e.time}</span>
          </li>
        ))}
      </ol>
    </Column>
  )
}

function InvoiceColumn({ invoice }) {
  return (
    <Column title={invoice.title}>
      {!invoice.present && <Empty>{invoice.empty || 'No invoices.'}</Empty>}
      <ul className="-mx-2 space-y-1 text-sm">
        {invoice.invoices.map((inv) => (
          <li key={inv.invoice_id} className={'rounded px-2 py-1.5 ' + (inv.mismatch ? 'mismatch pl-3' : '')}>
            <span className="flex justify-between gap-3">
              <span className="font-mono text-[13px] font-medium">{inv.invoice_id}</span>
              <span className="font-medium tabular-nums">{inv.mismatch && <Differs />} {inv.amount}</span>
            </span>
            <span className={'mt-0.5 block text-xs ' + (inv.mismatch ? 'text-amber-ink' : 'text-muted')}>
              {inv.kind},{' '}
              <span className={inv.carrier_mismatch ? 'mismatch rounded px-1.5 font-medium text-amber-ink' : ''}>
                {inv.carrier_mismatch && <Differs />} {inv.carrier}
              </span>
              <span className="block tabular-nums">{inv.date}</span>
            </span>
          </li>
        ))}
      </ul>
    </Column>
  )
}

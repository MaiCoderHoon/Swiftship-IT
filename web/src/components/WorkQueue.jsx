// The work queue, already sorted by money at risk on the server. Money comes first in each
// row because it decides what to open next. On a phone each row becomes a small block.
import { useEffect, useRef } from 'react'
import { EASE_OUT, EASE_SNAPPY, runMotion } from '../gsap.js'
import Notice from './Notice.jsx'
import { TypeIcon } from './Icons.jsx'

const DONE = { approve: 'Approved', resolve: 'Resolved', escalate: 'Escalated' }

export default function WorkQueue({ queue, selectedId, onSelect, lastAction, focus, onClearFocus, tierPicked }) {
  const sectionRef = useRef(null)
  const firstUnpriced = queue.find((r) => !r.priced)

  // Scroll-triggered stagger for queue rows and their coral risk bars.
  useEffect(() => runMotion(sectionRef.current, (gsap) => {
    const rows = gsap.utils.toArray('[data-queue-row]')
    if (!rows.length) return
    gsap.from(rows.slice(0, 18), {
      opacity: 0,
      y: 12,
      duration: 0.35,
      stagger: 0.025,
      ease: EASE_SNAPPY,
      clearProps: 'transform',
      scrollTrigger: {
        trigger: sectionRef.current,
        start: 'top 88%',
        once: true,
      },
    })
    gsap.from('[data-queue-bar]', {
      scaleX: 0,
      transformOrigin: 'right center',
      duration: 0.5,
      stagger: 0.025,
      ease: EASE_OUT,
      scrollTrigger: {
        trigger: sectionRef.current,
        start: 'top 85%',
        once: true,
      },
    })
  }), [queue.length, focus?.reason])

  return (
    <section ref={sectionRef} aria-labelledby="queue-title">
      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-2">
        <div>
          <h2 id="queue-title" className="text-2xl font-medium tracking-tight">Work queue</h2>
          <p className="mt-1 text-sm text-muted">
            {queue.length} {queue.length === 1 ? 'exception' : 'exceptions'}, most money at risk first.
            {tierPicked && ' Orphan records have no customer tier, so a tier filter hides them.'}
          </p>
        </div>
        {focus && (
          <p className="flex items-center gap-3 rounded-lg bg-lime px-3 py-2 text-sm">
            <span>Fix {focus.rank}: <span className="font-medium">{focus.label}</span></span>
            <button type="button" onClick={onClearFocus} className="underline underline-offset-4">Show all</button>
          </p>
        )}
      </div>

      {!queue.length && (
        <div className="mt-4"><Notice title="No exceptions match these filters.">Clear a filter to see the rest of the queue.</Notice></div>
      )}

      {queue.length > 0 && (
        <>
          <table className="mt-4 hidden w-full text-sm md:table">
            <thead className="sticky top-16 z-10 bg-wash">
              <tr>
                <th className="th w-32 rounded-l-lg text-right">At risk</th>
                <th className="th w-40 pl-6">Order</th>
                <th className="th">What is wrong</th>
                <th className="th">Carrier</th>
                <th className="th hidden lg:table-cell">Tier</th>
                <th className="th rounded-r-lg text-right">Value exposed</th>
              </tr>
            </thead>
            <tbody>
              {queue.flatMap((row) => [
                row === firstUnpriced && (
                  <tr key="unpriced"><td colSpan={6} className="px-3 pt-8 pb-2 text-xs text-muted">
                    No money is counted at risk below this line. Ordered by value exposed.
                  </td></tr>
                ),
                <tr
                  data-queue-row
                  key={row.id}
                  onClick={() => onSelect(row.id)}
                  className={'group cursor-pointer border-b border-line transition-colors hover:bg-wash ' + (selectedId === row.id ? 'bg-wash' : '')}
                >
                  <td className="td text-right tabular-nums">
                    <span className={row.priced ? 'text-base font-medium' : 'text-muted'}>{row.at_risk}</span>
                    {row.priced && <span data-queue-bar aria-hidden="true" className="mt-1 ml-auto block h-1 rounded-full bg-coral" style={{ width: `${row.weight}%` }} />}
                  </td>
                  <td className="td pl-6">
                    {/* The row is clickable for the mouse; this button is the keyboard and screen reader way in. */}
                    <button type="button" onClick={(e) => { e.stopPropagation(); onSelect(row.id) }}
                      className="font-mono text-[13px] font-medium whitespace-nowrap underline-offset-4 group-hover:underline">
                      {row.order_id}
                    </button>
                    {row.invoice_id && <span className="block font-mono text-xs text-muted">{row.invoice_id}</span>}
                  </td>
                  <td className="td">
                    <span className="flex flex-wrap items-center gap-x-1.5 font-medium">
                      <TypeIcon type={row.type} />{row.type_label}
                      <Logged action={lastAction(row)} />
                    </span>
                    <span className="mt-0.5 block text-muted">{row.detail}</span>
                  </td>
                  <td className="td">{row.carrier}</td>
                  <td className="td hidden lg:table-cell">{row.tier || <span className="text-muted">None</span>}</td>
                  <td className="td text-right text-muted tabular-nums">{row.value_exposed}</td>
                </tr>,
              ])}
            </tbody>
          </table>

          <ul className="mt-4 divide-y divide-line border-y border-line md:hidden">
            {queue.map((row) => (
              <li data-queue-row key={row.id}>
                <button type="button" onClick={() => onSelect(row.id)} className="block w-full py-3.5 text-left text-sm">
                  <span className="flex items-baseline justify-between gap-3">
                    <span className="font-mono text-[13px] font-medium">{row.order_id}</span>
                    <span className={'tabular-nums ' + (row.priced ? 'text-base font-medium' : 'text-muted')}>{row.at_risk}</span>
                  </span>
                  <span className="mt-1 flex flex-wrap items-center gap-x-1.5 font-medium">
                    <TypeIcon type={row.type} />{row.type_label}<Logged action={lastAction(row)} />
                  </span>
                  <span className="mt-0.5 block text-muted">{row.detail}</span>
                  <span className="mt-1 block text-xs text-muted">
                    {row.carrier}{row.tier && `, ${row.tier}`}, {row.value_exposed} exposed
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  )
}

function Logged({ action }) {
  if (!action) return null
  return <span className="rounded bg-lime px-1.5 text-xs font-medium text-forest">{DONE[action.action] || action.action}</span>
}

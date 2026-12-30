// The audit log: one row per Approve / Resolve / Escalate press, newest first.
import { useEffect, useRef } from 'react'
import { EASE_SNAPPY, runMotion } from '../gsap.js'
import Notice from './Notice.jsx'

export default function ActionLog({ actions, status }) {
  const rootRef = useRef(null)

  useEffect(() => {
    if (!actions?.length) return undefined
    return runMotion(rootRef.current, (gsap) => {
      gsap.from('[data-action-row]', {
        opacity: 0,
        y: 10,
        stagger: 0.03,
        duration: 0.35,
        ease: EASE_SNAPPY,
        clearProps: 'transform',
      })
    })
  }, [actions?.length])

  return (
      <section ref={rootRef} aria-labelledby="log-title">
        <h1 id="log-title" className="text-2xl font-medium tracking-tight">Action log</h1>
        <p className="mt-1 max-w-2xl text-sm text-muted">
          Every Approve, Resolve and Escalate, newest first, with the amounts at that moment. An action does not change any figure.
        </p>
        <div className="mt-6">
          {status.state === 'error' ? <Notice error title="Action log unavailable.">{status.message}</Notice>
            : !actions ? <Notice title="Loading the action log…" />
              : !actions.length ? <Notice title="No actions yet.">Open an exception in the work queue and press Approve, Resolve or Escalate.</Notice>
                : <Table actions={actions} />}
        </div>
      </section>
      )
}

      function Table({actions}) {
  return (
      <div className="overflow-x-auto">
        <table className="w-full min-w-3xl text-sm">
          <thead className="bg-wash">
            <tr>
              <th className="th rounded-l-lg">Time</th>
              <th className="th">Action</th>
              <th className="th">Order</th>
              <th className="th">Issue</th>
              <th className="th">Exception ID</th>
              <th className="th text-right">At risk</th>
              <th className="th text-right">Value exposed</th>
              <th className="th rounded-r-lg">Data</th>
            </tr>
          </thead>
          <tbody>
            {actions.map((a) => (
                <tr data-action-row key={a.id} className="border-b border-line">
                  <td className="td whitespace-nowrap text-muted tabular-nums">{a.time}</td>
                  <td className="td font-medium capitalize">{a.action}</td>
                  <td className="td font-mono text-[13px]">{a.order_id}</td>
                  <td className="td font-mono text-xs text-muted">{a.reason}</td>
                  <td className="td text-muted tabular-nums">{a.exception_id}</td>
                  <td className="td text-right font-medium tabular-nums">{a.amount}</td>
                  <td className="td text-right text-muted tabular-nums">{a.value_exposed}</td>
                  <td className="td capitalize">{a.view}</td>
                </tr>
          ))}
              </tbody>
      </table>
      </div>
      )
}

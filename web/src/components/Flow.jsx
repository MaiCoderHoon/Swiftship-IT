// The money flow, top to bottom: 3 systems -> 4 exception types -> top 3 fixes.
// Each bar is one exception. Bar heights and ribbon widths are layout weights from the
// server; the dollars shown are the server's own text.
//
// The drawings between the rows use a 1000-wide canvas stretched to fit, so the middle of
// column i of n is always at the same place, whatever the screen width.
import { useEffect, useRef, useState } from 'react'
import { motion } from 'motion/react'
import { EASE_OUT, EASE_SNAPPY, runMotion } from '../gsap.js'
import { TypeIcon } from './Icons.jsx'

const WIDTH = 1000
const middle = (i, n) => ((i + 0.5) / n) * WIDTH
const RIBBON = 2.4 // canvas units per percent of the money at risk

export default function Flow({ flow, activeType, activeReason, onType, onFix, onOpen }) {
  const [hot, setHot] = useState(null) // the exception type under the pointer
  const rootRef = useRef(null)
  const lit = hot || activeType
  const dim = (type) => lit && lit !== type

  // Choreographed top-to-bottom GSAP flow: systems -> connectors -> bars -> ribbons -> top fixes.
  useEffect(() => runMotion(rootRef.current, (gsap) => {
    const tl = gsap.timeline({ defaults: { ease: EASE_OUT } })

    tl.from('[data-flow-system]', {
      opacity: 0,
      y: -10,
      stagger: 0.06,
      duration: 0.35,
    })

    // Draw the connector curves from their actual SVG length.
    const connectors = gsap.utils.toArray('[data-flow-connector]')
    connectors.forEach((path) => {
      const len = path.getTotalLength()
      gsap.set(path, { strokeDasharray: len, strokeDashoffset: len })
    })
    tl.to(connectors, {
      strokeDashoffset: 0,
      duration: 0.55,
      stagger: 0.025,
      ease: EASE_SNAPPY,
      clearProps: 'strokeDasharray,strokeDashoffset',
    }, '-=0.22')

    // Grow each exception bar upward in a crisp wave.
    tl.from('[data-flow-bar]', {
      scaleY: 0,
      transformOrigin: 'bottom center',
      duration: 0.45,
      stagger: { each: 0.012, from: 'start' },
      ease: 'power3.out',
      clearProps: 'transform',
    }, '-=0.38')

    // Reveal the lime ribbons sweeping down into the top 3 fixes.
    tl.from('[data-flow-ribbons]', {
      clipPath: 'inset(0 0 100% 0)',
      duration: 0.55,
      ease: EASE_OUT,
      clearProps: 'clipPath',
    }, '-=0.25')

    // Land the top 3 fix cards.
    tl.from('[data-flow-fix]', {
      opacity: 0,
      y: 18,
      duration: 0.45,
      stagger: 0.08,
      ease: EASE_OUT,
    }, '-=0.3')
  }), [flow.fixes.length, flow.types.length])

  return (
    <section ref={rootRef} aria-label="Where the money comes from, and what to fix">
      <ol className="hidden grid-cols-3 lg:grid">
        {flow.systems.map((s) => <li data-flow-system key={s.key} className="text-center text-sm font-medium">{s.label}</li>)}
      </ol>
      <svg viewBox={`0 0 ${WIDTH} 48`} preserveAspectRatio="none" aria-hidden="true" className="mt-1.5 hidden h-12 w-full lg:block">
        {flow.types.flatMap((t, i) => (flow.reads[t.type] || []).map((key) => {
          const from = middle(flow.systems.findIndex((s) => s.key === key), flow.systems.length)
          const to = middle(i, flow.types.length)
          return (
            <path data-flow-connector key={t.type + key} d={`M${from} 0 C${from} 30 ${to} 18 ${to} 48`} fill="none" vectorEffect="non-scaling-stroke"
              className={'transition-opacity ' + (lit === t.type ? 'marching stroke-ink' : 'stroke-line-2') + (dim(t.type) ? ' opacity-40' : '')} />
          )
        }))}
      </svg>

      <div className="grid grid-cols-1 gap-y-6 sm:grid-cols-2 lg:grid-cols-4">
        {flow.types.map((t) => {
          const inTopThree = flow.fixes.some((f) => f.type === t.type)
          return (
            <div
              key={t.type}
              onMouseEnter={() => setHot(t.type)}
              onMouseLeave={() => setHot(null)}
              className="px-2"
            >
              <Bars items={t.items} onOpen={onOpen} faded={dim(t.type)} />
              <button
                type="button"
                aria-pressed={activeType === t.type}
                onClick={() => onType(activeType === t.type ? '' : t.type)}
                title={activeType === t.type ? 'Show every type again' : `Show only ${t.label} in the work queue`}
                className={'w-full rounded-b-lg border-t-2 border-ink px-2 pt-2 pb-2.5 text-center transition-colors hover:bg-wash ' +
                  (activeType === t.type ? 'bg-wash' : '')}
              >
                <span className="flex items-center justify-center gap-1.5 text-sm font-medium"><TypeIcon type={t.type} />{t.label}</span>
                <span className="mt-0.5 block text-xl font-medium tabular-nums">{t.at_risk}</span>
                <span className="block text-xs text-muted">
                  {t.count} exceptions{t.share > 0 && !inTopThree && ', not in the top three fixes'}
                  {t.count > 0 && t.share === 0 && ', no money counted'}
                </span>
              </button>
            </div>
          )
        })}
      </div>

      <Ribbons flow={flow} dim={dim} />

      <h2 className="mt-8 mb-3 text-sm font-medium lg:sr-only">Fix these first</h2>
      {flow.fixes.length === 0 && <p className="mt-4 text-center text-sm text-muted">No money at risk for these filters, so there is nothing to rank.</p>}
      <ol className="grid grid-cols-1 gap-3 lg:grid-cols-3 lg:gap-4">
        {flow.fixes.map((f) => {
          const first = f.rank === 1
          return (
            <li data-flow-fix key={f.reason} className={first ? 'on-forest' : ''}>
              <button
                type="button"
                onClick={() => onFix(f)}
                onMouseEnter={() => setHot(f.type)}
                onMouseLeave={() => setHot(null)}
                aria-pressed={activeReason === f.reason}
                className={'group flex h-full w-full flex-col rounded-xl border p-4 text-left transition-colors ' +
                  (first ? 'border-forest bg-forest text-panel hover:bg-forest-2' : 'border-line-2 bg-panel hover:border-ink') +
                  (activeReason === f.reason ? ' ring-2 ring-lime ring-offset-2 ring-offset-panel' : '')}
              >
                <span className="leading-snug font-medium">{f.rank}. {f.label}</span>
                <span className="mt-auto flex flex-wrap items-baseline justify-between gap-x-3 pt-4">
                  <span className={'text-2xl font-medium tracking-tight ' + (first ? 'text-lime' : '')}>{f.at_risk}</span>
                  <span className={'text-sm ' + (first ? 'text-mist' : 'text-muted')}>
                    {f.orders} {f.orders === 1 ? 'order' : 'orders'}
                    <span className={'ml-3 font-medium underline-offset-4 group-hover:underline ' + (first ? 'text-panel' : 'text-ink')}>Show in queue</span>
                  </span>
                </span>
              </button>
            </li>
          )
        })}
      </ol>
    </section>
  )
}

// Mouse users can point at and open a single bar. Keyboard users have the same rows, with
// the same figures, in the work queue, so the bars are kept out of the tab order.
function Bars({ items, onOpen, faded }) {
  const [over, setOver] = useState(null)
  return (
    <div className="relative" aria-hidden="true" onMouseLeave={() => setOver(null)}>
      <div className={'flex h-16 items-end justify-center px-2 transition-opacity sm:h-28 ' + (faded ? 'opacity-35' : '')}>
        {items.map((x) => (
          <div key={x.id} onMouseEnter={() => setOver(x)} onClick={() => onOpen(x.id)}
            className="group flex h-full max-w-3.5 flex-1 cursor-pointer items-end px-px sm:px-[1.5px]">
            <div
              data-flow-bar
              style={{ height: x.priced ? `${x.weight}%` : '14%' }}
              className={'w-full rounded-t-[3px] transition-colors ' + (x.priced ? 'min-h-0.5 bg-coral group-hover:bg-ink' : 'hatch group-hover:border-ink')}
            />
          </div>
        ))}
      </div>
      {over && (
        <p className="pointer-events-none absolute -top-3 left-1/2 z-10 -translate-x-1/2 rounded-lg bg-forest px-3 py-1.5 text-xs whitespace-nowrap text-panel">
          <span className="font-mono">{over.order_id}</span>{' '}
          {over.priced ? <><b className="font-semibold">{over.at_risk}</b> at risk</> : <>{over.value_exposed} exposed, none counted</>}
        </p>
      )}
    </div>
  )
}

// A ribbon is as wide as its fix's part of all money at risk, on one scale for all of them.
function Ribbons({ flow, dim }) {
  return (
    <svg data-flow-ribbons viewBox={`0 0 ${WIDTH} 64`} preserveAspectRatio="none" aria-hidden="true" className="hidden h-16 w-full lg:block">
      {flow.types.flatMap((t, i) => {
        const fixes = flow.fixes.filter((f) => f.type === t.type)
        // Ribbons of one type leave side by side, centred under it.
        let x = middle(i, flow.types.length) - (fixes.reduce((sum, f) => sum + f.share, 0) * RIBBON) / 2
        return fixes.map((f) => {
          const width = f.share * RIBBON
          const a = x
          const b = middle(f.rank - 1, 3) - width / 2
          x += width
          const d = `M${a} 0 C${a} 36 ${b} 28 ${b} 64 L${b + width} 64 C${b + width} 28 ${a + width} 36 ${a + width} 0 Z`
          return (
            <motion.path key={f.reason} initial={false} animate={{ d }} transition={{ duration: 0.4 }}
              className={'fill-lime stroke-panel transition-opacity ' + (dim(t.type) ? 'opacity-30' : '')} vectorEffect="non-scaling-stroke" />
          )
        })
      })}
    </svg>
  )
}

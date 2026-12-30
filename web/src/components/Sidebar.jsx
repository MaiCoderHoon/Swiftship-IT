// The frame: where you are, and which data you are looking at. The data card turns lime in
// the demo copy, so demo figures can never be mistaken for the real ones.
import { useEffect, useRef } from 'react'
import { EASE_OUT, runMotion } from '../gsap.js'
import { Logo } from './Icons.jsx'

export default function Sidebar({ tab, onTab, counts, view, onView, asOf, busy, onFeed, onReset }) {
  const asideRef = useRef(null)
  const tabs = [
    ['queue', 'Control tower', null],
    ['quarantine', 'Quarantine', counts.quarantined],
    ['causes', 'Root causes', null],
    ['actions', 'Action log', counts.actions],
  ]

  useEffect(() => runMotion(asideRef.current, (gsap) => {
    const tl = gsap.timeline({ defaults: { ease: EASE_OUT, clearProps: 'opacity,transform' } })
    tl.from('[data-sb-brand]', { opacity: 0.2, y: -6, duration: 0.28 })
      .from('[data-sb-nav] button', { opacity: 0.2, x: -8, stagger: 0.035, duration: 0.25 }, '-=0.18')
      .from('[data-sb-card]', { opacity: 0.2, y: 10, duration: 0.3 }, '-=0.15')
  }), [])

  return (
    <aside ref={asideRef} className="on-forest flex flex-col gap-4 rounded-2xl bg-forest p-4 text-panel lg:sticky lg:top-3 lg:h-[calc(100vh-1.5rem)] lg:gap-8 lg:overflow-y-auto">
      <div data-sb-brand role="img" aria-label="SwiftShip" className="flex items-center gap-2 px-1 lg:pt-2">
        <Logo top="fill-white" bottom="fill-lime" className="size-9" />
        <span aria-hidden="true" className="text-lg font-extrabold tracking-[0.05em] text-white">SWIFTSHIP</span>
      </div>

      <nav data-sb-nav aria-label="Main" className="flex gap-1 lg:flex-col">
        {tabs.map(([key, label, count]) => (
          <button
            key={key}
            type="button"
            aria-current={tab === key ? 'page' : undefined}
            onClick={() => onTab(key)}
            className={
              'flex min-h-10 flex-1 items-center justify-center gap-2 rounded-lg px-2 text-sm font-medium whitespace-nowrap transition-colors sm:px-3 lg:flex-none lg:justify-between ' +
              (tab === key ? 'bg-forest-2 text-lime' : 'text-mist hover:bg-forest-2/60 hover:text-panel')
            }
          >
            {label}
            {count != null && <span className="text-xs tabular-nums opacity-80">{count}</span>}
          </button>
        ))}
      </nav>

      <DataCard {...{ view, onView, asOf, busy, onFeed, onReset }} />
    </aside>
  )
}

function DataCard({ view, onView, asOf, busy, onFeed, onReset }) {
  const demo = view === 'demo'
  const button = 'rounded-lg border px-3 py-2 text-sm font-medium transition-colors disabled:opacity-50 ' +
    (demo ? 'border-forest/40 hover:bg-forest/10' : 'border-forest-3 hover:bg-forest-3/60')
  return (
    <section
      data-sb-card
      aria-label="Data shown"
      className={'rounded-xl p-3 transition-colors sm:max-lg:grid sm:max-lg:grid-cols-[11rem_1fr_auto] sm:max-lg:items-center sm:max-lg:gap-x-4 lg:mt-auto ' + (demo ? 'bg-lime text-forest [&_:focus-visible]:outline-forest' : 'bg-forest-2')}
    >
      <div role="group" aria-label="Choose the data" className={'grid grid-cols-2 rounded-lg p-1 ' + (demo ? 'bg-forest/10' : 'bg-forest')}>
        {[['live', 'Live'], ['demo', 'Demo']].map(([key, label]) => (
          <button
            key={key}
            type="button"
            aria-pressed={view === key}
            onClick={() => onView(key)}
            className={'rounded-md py-1.5 text-sm font-medium transition-colors ' +
              (view !== key ? 'opacity-75 hover:opacity-100' : demo ? 'bg-forest text-lime' : 'bg-panel text-forest')}
          >
            {label}
          </button>
        ))}
      </div>
      <p className={'mt-3 px-1 text-xs leading-relaxed sm:max-lg:mt-0 ' + (demo ? '' : 'text-mist')}>
        {demo
          ? 'A demo copy, shared by everyone who opens this page. The real data is unchanged.'
          : 'The real data. Demo changes never alter it.'}
        {asOf && <span className="mt-1 block">As of {asOf}</span>}
      </p>
      <div className="mt-3 grid grid-cols-2 gap-2 sm:max-lg:mt-0 lg:grid-cols-1">
        <button type="button" className={button} onClick={onFeed} disabled={busy}>Simulate dirty feed</button>
        <button type="button" className={button} onClick={onReset} disabled={busy}>Reset demo</button>
      </div>
      <p role="status" className="px-1 text-xs">{busy && <span className="mt-2 block">Working…</span>}</p>
    </section>
  )
}

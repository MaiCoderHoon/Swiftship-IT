import { useEffect, useRef } from 'react'
import { EASE_OUT, EASE_SNAPPY, runMotion } from '../gsap.js'

// The answer first: how much money is at risk. Everything beside it explains that figure.
// At risk, disputed and credited stay three separate figures, and value exposed is never added.

export default function Overview({ money, kpis, filters, options, onReviewQuarantine }) {
  const rootRef = useRef(null)
  const [whole, decimals] = money.at_risk.split('.')
  const typeLabel = options.types.find((t) => t.value === filters.exception_type)?.label
  const scope = [filters.carrier, filters.tier, typeLabel].filter(Boolean).join(', ')
  const b = kpis.breach_rate

  // Animate the hero figure and flanking KPIs on mount (and softly refresh on filter change).
  useEffect(() => runMotion(rootRef.current, (gsap) => {
    const tl = gsap.timeline({ defaults: { ease: EASE_OUT } })
    tl.from('[data-hero-label]', { opacity: 0, y: 10, duration: 0.35 })
      .from('[data-hero-amount]', {
        opacity: 0,
        y: 26,
        clipPath: 'inset(0 0 100% 0)',
        duration: 0.65,
        clearProps: 'clipPath',
      }, '-=0.18')
      .from('[data-hero-sub]', { opacity: 0, y: 8, duration: 0.35 }, '-=0.35')
      .from('[data-kpi-left] > div', {
        opacity: 0,
        x: -14,
        stagger: 0.06,
        duration: 0.4,
        ease: EASE_SNAPPY,
      }, '-=0.4')
      .from('[data-kpi-right] > div', {
        opacity: 0,
        x: 14,
        stagger: 0.06,
        duration: 0.4,
        ease: EASE_SNAPPY,
      }, '<')

    // Subtle breathing pulse on the coral "money at risk" dot.
    gsap.to('[data-risk-dot]', {
      scale: 1.35,
      opacity: 0.65,
      duration: 1.6,
      repeat: -1,
      yoyo: true,
      ease: 'sine.inOut',
    })
  }), [money.at_risk, scope])

  return (
    <section ref={rootRef} aria-label="Money at risk" className="grid items-start gap-x-10 xl:items-center gap-y-8 md:grid-cols-2 xl:grid-cols-[1fr_auto_1fr]">
      <div className="text-center md:col-span-2 xl:order-2 xl:col-span-1">
        <h1 data-hero-label className="flex items-center justify-center gap-2 text-sm font-medium">
          <span data-risk-dot aria-hidden="true" className="size-2 rounded-full bg-coral" /> Money at risk
        </h1>
        <p data-hero-amount className="mt-1 text-[clamp(3.5rem,8vw,6.5rem)] leading-none font-medium tracking-[-0.055em]">
          {whole}<span className="text-[0.5em] ml-[0.08em] tracking-tight text-muted">.{decimals}</span>
        </p>
        <p data-hero-sub className="mt-3 text-sm text-muted">
          {scope ? <>Showing <span className="font-medium text-ink">{scope}</span></> : 'Late penalties, overcharges and unmatched invoices'}
          {typeLabel && <span className="mt-1 block text-xs">The breach rate, overcharges and flow still cover every type.</span>}
        </p>
      </div>

      <dl data-kpi-left className="divide-y divide-line xl:order-1">
        <Line label="Value exposed" value={money.value_exposed} note="Full value touched by a problem. Not a loss." />
        <Line label="Disputed" value={money.disputed} note="No dispute data yet" />
        <Line label="Credited" value={money.credited} note="No dispute data yet" />
      </dl>

      <dl data-kpi-right className="divide-y divide-line xl:order-3">
        <Line
          label="SLA breach rate"
          value={b.rate}
          note={<>
            {b.late} late of {b.due} due
            {Object.entries(b.by_tier || {}).map(([tier, t]) => (
              <span key={tier} className="block">{tier} {t.rate} ({t.late} of {t.due})</span>
            ))}
          </>}
        />
        <Line label="Overcharges found" value={kpis.overcharges.count} note={`${kpis.overcharges.dollars} at risk`} />
        <Line
          label="Quarantined records"
          value={kpis.quarantined}
          note={<button type="button" onClick={onReviewQuarantine} className="underline underline-offset-4 hover:text-ink">Review records</button>}
        />
      </dl>
    </section>
  )
}

function Line({ label, value, note }) {
  return (
    <div className="flex items-start justify-between gap-4 py-2.5">
      <dt className="text-sm">
        {label}
        <span className="block text-xs leading-relaxed text-muted">{note}</span>
      </dt>
      <dd className="text-lg font-medium tabular-nums">{value}</dd>
    </div>
  )
}

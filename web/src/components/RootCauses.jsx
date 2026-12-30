// Part C on the page: the three exceptions with the most money at risk, and what happened.
// The same facts as docs/root-causes.md. Every figure, date and timeline position arrives
// from the server; this page only places them.
import { useEffect, useRef } from 'react'
import { EASE_OUT, EASE_SNAPPY, runMotion } from '../gsap.js'
import { TypeIcon } from './Icons.jsx'
import Notice from './Notice.jsx'

export default function RootCauses({ data, status, demo, onRetry }) {
  const rootRef = useRef(null)

  useEffect(() => {
    if (!data?.causes?.length) return undefined
    return runMotion(rootRef.current, (gsap) => {
      const tl = gsap.timeline({ defaults: { ease: EASE_OUT } })
      tl.from('[data-rc-head]', { opacity: 0, y: 12, duration: 0.4 })
        .from('[data-rc-total]', { opacity: 0, y: 16, duration: 0.45 }, '-=0.25')
        .from('[data-rc-chip]', { opacity: 0, y: 10, stagger: 0.06, duration: 0.35, ease: EASE_SNAPPY }, '-=0.2')

      // Each cause card reveals in order: immediate for cards in view, scroll-triggered below.
      gsap.utils.toArray('[data-rc-card]').forEach((card, i) => {
        const inView = card.getBoundingClientRect().top < window.innerHeight * 0.92
        const cardTl = gsap.timeline({
          defaults: { ease: EASE_OUT },
          scrollTrigger: inView ? undefined : { trigger: card, start: 'top 88%', once: true },
          delay: inView ? 0.12 + i * 0.1 : 0,
        })
        cardTl.from(card, { opacity: 0, y: 18, duration: 0.4, clearProps: 'opacity,transform' })
          .from(card.querySelectorAll('[data-rc-dot]'), {
            scale: 0,
            duration: 0.25,
            stagger: 0.05,
            ease: 'back.out(1.7)',
            clearProps: 'transform',
          }, '-=0.18')
          .from(card.querySelectorAll('[data-rc-silence]'), {
            scaleX: 0,
            transformOrigin: 'left center',
            duration: 0.5,
            ease: EASE_OUT,
            clearProps: 'transform',
          }, '-=0.15')
          .from(card.querySelectorAll('[data-rc-late]'), {
            scaleX: 0,
            transformOrigin: 'left center',
            duration: 0.4,
            ease: EASE_OUT,
            clearProps: 'transform',
          }, '-=0.25')
          .from(card.querySelectorAll('[data-rc-fact]'), {
            opacity: 0,
            x: 8,
            stagger: 0.035,
            duration: 0.28,
            ease: EASE_SNAPPY,
            clearProps: 'opacity,transform',
          }, '-=0.4')
      })
    })
  }, [data?.causes?.length])

  if (status.state === 'error') {
    return (
      <Notice error title="The root causes could not be loaded."
        action={<button type="button" className="btn" onClick={onRetry}>Try again</button>}>{status.message}</Notice>
    )
  }
  if (!data) return <Skeleton />

  return (
    <div ref={rootRef}>
      <header className="flex flex-wrap items-end justify-between gap-6">
        <div data-rc-head className="max-w-2xl">
          <p className="flex items-center gap-2 text-sm font-medium text-muted">
            <TypeIcon type="sla_breach" /> Diagnosis
          </p>
          <h1 className="mt-1 text-3xl font-medium tracking-tight sm:text-4xl">Root causes</h1>
          <p className="mt-3 text-sm leading-relaxed text-muted">
            The three single exceptions with the most money at risk, as of {data.as_of}. Each sentence is a fixed
            template filled in from the database, with no LLM, and every figure is checked against it.
          </p>
        </div>
        <div data-rc-total className="text-right">
          <p className="flex items-center justify-end gap-2 text-sm font-medium">
            <span aria-hidden="true" className="size-2 rounded-full bg-coral" /> Top 3 penalties
          </p>
          <p className="mt-1 text-4xl font-medium tracking-tight tabular-nums sm:text-5xl">{data.total}</p>
        </div>
      </header>

      {demo && (
        <p className="mt-6 rounded-lg border border-line-2 bg-wash px-4 py-2.5 text-sm">
          These always come from the real data, not the demo copy.
        </p>
      )}

      <nav aria-label="Top 3 exceptions" className="mt-8 grid gap-3 sm:grid-cols-3">
        {data.causes.map((c) => (
          <button data-rc-chip key={c.order_id} type="button"
            onClick={() => document.getElementById(c.order_id)?.scrollIntoView({ behavior: 'smooth' })}
            className="group flex items-center justify-between gap-3 rounded-xl border border-line bg-wash px-4 py-3 transition-colors hover:border-line-2 hover:bg-panel">
            <span className="flex items-center gap-3">
              <span className="font-mono text-xs text-muted">0{c.rank}</span>
              <span className="font-mono text-sm font-medium">{c.order_id}</span>
            </span>
            <span className="text-sm font-medium tabular-nums text-risk">{c.penalty}</span>
          </button>
        ))}
      </nav>

      <div className="mt-8 space-y-6">
        {data.causes.map((c) => <Cause key={c.order_id} cause={c} />)}
      </div>

      <p className="mt-8 flex flex-wrap items-center justify-between gap-3 text-xs leading-relaxed text-muted">
        <span>Penalty rates are assumptions to confirm with SwiftShip. Refund claims are listed but not counted yet.</span>
        <a className="underline underline-offset-4 hover:text-ink" href="/docs/root-causes.md" target="_blank" rel="noreferrer">
          Open as Markdown
        </a>
      </p>
    </div>
  )
}

function Cause({ cause: c }) {
  return (
    <article
      data-rc-card
      id={c.order_id}
      aria-labelledby={`${c.order_id}-title`}
      className="scroll-mt-6 overflow-hidden rounded-2xl border border-line bg-panel"
    >
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-line bg-wash/60 px-5 py-5 sm:px-6">
        <div className="flex items-start gap-4">
          <span aria-hidden="true" className="font-mono text-4xl leading-none font-medium text-line-2">0{c.rank}</span>
          <div>
            <h2 id={`${c.order_id}-title`} className="font-mono text-xl font-medium">
              <span className="sr-only">Number {c.rank}: </span>{c.order_id}
            </h2>
            <div className="mt-2 flex flex-wrap gap-1.5">
              <Badge tone={c.delivered ? 'amber' : 'risk'}>{c.headline}</Badge>
              <Badge>Carrier {c.carrier}</Badge>
              <Badge tone={c.tier === 'Enterprise' ? 'forest' : undefined}>{c.tier}</Badge>
            </div>
          </div>
        </div>
        <div className="text-right">
          <p className="text-xs text-muted">SLA penalty</p>
          <p className="text-3xl font-medium tracking-tight tabular-nums text-risk">{c.penalty}</p>
          <p className="text-xs text-muted">{c.late_by} late</p>
        </div>
      </div>

      <div className="grid gap-8 px-5 py-6 sm:px-6 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
        <div className="min-w-0">
          <h3 className="text-xs font-medium tracking-wider text-muted uppercase">What happened</h3>
          <p className="mt-2 text-[15px] leading-relaxed">{c.story}</p>
          <Timeline timeline={c.timeline} lateBy={c.late_by} />
        </div>

        <div className="min-w-0">
          <h3 className="text-xs font-medium tracking-wider text-muted uppercase">The records</h3>
          <dl className="mt-1 divide-y divide-line">
            {c.facts.map((f, i) => (
              <div data-rc-fact key={i} className="flex items-start justify-between gap-4 py-2.5">
                <dt className="text-sm">
                  {f.label}
                  {f.note && <span className="block text-xs leading-relaxed text-muted">{f.note}</span>}
                </dt>
                <dd className="text-right text-sm font-medium tabular-nums">{f.value}</dd>
              </div>
            ))}
          </dl>
        </div>
      </div>
    </article>
  )
}

// Three lanes on one time axis: the carrier events, the longest silence, and the time late.
function Timeline({ timeline, lateBy }) {
  const { marks, late, silence } = timeline
  const promised = marks.find((m) => m.kind === 'promised')
  const first = marks[0]
  const last = marks[marks.length - 1]
  const bar = (from, to) => ({ left: `${from}%`, width: `${Math.max(to - from, 0.8)}%` })

  return (
    <figure className="mt-6 rounded-xl border border-line p-4">
      <figcaption className="sr-only">
        Timeline from {first.at} to {last.at}. Promised {promised?.at}.
      </figcaption>
      <div aria-hidden="true" className="grid grid-cols-[6.5rem_minmax(0,1fr)] items-center gap-x-3 gap-y-3 text-xs">
        <span />
        <div className="relative h-5">
          {promised && (
            <span className="absolute bottom-0 -translate-x-1/2 rounded bg-forest px-1.5 py-0.5 text-[11px] font-medium whitespace-nowrap text-lime"
              style={{ left: `${clamp(promised.pos, 8, 92)}%` }}>Promised</span>
          )}
        </div>

        <Lane label="Carrier events" />
        <Track promised={promised}>
          <div className="absolute inset-x-0 top-1/2 h-px -translate-y-1/2 bg-line-2" />
          {marks.map((m, i) => (
            <span data-rc-dot key={i} title={`${m.label}, ${m.at}`}
              className={'absolute top-1/2 size-3 -translate-x-1/2 -translate-y-1/2 rounded-full ring-2 ring-panel ' + DOT[m.kind]}
              style={{ left: `${m.pos}%` }} />
          ))}
        </Track>

        {silence && <Lane label="Longest silence" sub={silence.label.replace(' silent', '')} />}
        {silence && (
          <Track promised={promised}>
            <div data-rc-silence className="absolute inset-y-1 origin-left rounded-full border border-amber-2 bg-amber"
              style={bar(silence.from, silence.to)} />
          </Track>
        )}

        <Lane label="Late" sub={lateBy} />
        <Track promised={promised}>
          <div data-rc-late className="absolute inset-y-1 origin-left rounded-full bg-coral"
            style={bar(late.from, late.to)} />
        </Track>

        <span />
        <div className="flex justify-between gap-4 text-[11px] text-muted tabular-nums">
          <span>{first.at}</span><span>{last.at}</span>
        </div>
      </div>

      <ol className="mt-4 grid gap-x-6 gap-y-1.5 border-t border-line pt-3 text-xs sm:grid-cols-2">
        {marks.map((m, i) => (
          <li key={i} className="flex items-center gap-2">
            <span aria-hidden="true" className={'size-2.5 shrink-0 rounded-full ' + DOT[m.kind]} />
            <span className={m.kind === 'promised' || m.kind === 'as_of' ? 'font-medium' : ''}>{m.label}</span>
            <span className="ml-auto text-muted tabular-nums">{m.at}</span>
          </li>
        ))}
      </ol>
      {silence && (
        <p className="mt-3 flex items-center gap-2 text-xs text-amber-ink">
          <span aria-hidden="true" className="h-2 w-4 rounded-full border border-amber-2 bg-amber" />
          {silence.label}, {silence.between}
        </p>
      )}
    </figure>
  )
}

const DOT = {
  event: 'bg-forest',
  delivered: 'bg-lime ring-forest!',
  promised: 'bg-panel border-2 border-forest',
  as_of: 'bg-panel border-2 border-dashed border-coral',
}

function Lane({ label, sub }) {
  return (
    <span className="leading-tight text-muted">
      {label}
      {sub && <span className="block font-medium text-ink tabular-nums">{sub}</span>}
    </span>
  )
}

function Track({ promised, children }) {
  return (
    <div className="relative h-6">
      {children}
      {promised && <span className="absolute -inset-y-1.5 border-l border-dashed border-forest/60" style={{ left: `${promised.pos}%` }} />}
    </div>
  )
}

function Badge({ tone, children }) {
  const tones = {
    risk: 'border-coral/40 bg-coral/10 text-risk',
    amber: 'border-amber-2/50 bg-amber text-amber-ink',
    forest: 'border-forest bg-forest text-lime',
  }
  return (
    <span className={'rounded-md border px-2 py-0.5 text-xs font-medium ' + (tones[tone] || 'border-line-2 bg-panel text-ink')}>
      {children}
    </span>
  )
}

const clamp = (n, lo, hi) => Math.min(hi, Math.max(lo, n))

function Skeleton() {
  return (
    <div role="status" aria-label="Loading the root causes" className="animate-pulse">
      <div className="h-24 w-full max-w-xl rounded-xl bg-wash" />
      <div className="mt-8 grid gap-3 sm:grid-cols-3">{[0, 1, 2].map((i) => <div key={i} className="h-12 rounded-xl bg-wash" />)}</div>
      <div className="mt-8 space-y-6">{[0, 1, 2].map((i) => <div key={i} className="h-80 rounded-2xl bg-wash" />)}</div>
    </div>
  )
}

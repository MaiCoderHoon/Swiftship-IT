import { useCallback, useEffect, useRef, useState } from 'react'
import { MotionConfig } from 'motion/react'
import { EASE_OUT, runMotion } from './gsap.js'
import {
  fetchActions, fetchDashboard, fetchException, fetchQuarantine, fetchRootCauses, sendAction, sendFeed, sendFix, sendReset,
} from './api.js'
import ActionLog from './components/ActionLog.jsx'
import DemoReport from './components/DemoReport.jsx'
import CarrierTotals from './components/CarrierTotals.jsx'
import DetailPanel from './components/DetailPanel.jsx'
import Filters from './components/Filters.jsx'
import Flow from './components/Flow.jsx'
import { Logo } from './components/Icons.jsx'
import Notice from './components/Notice.jsx'
import Overview from './components/Overview.jsx'
import Quarantine from './components/Quarantine.jsx'
import RootCauses from './components/RootCauses.jsx'
import Sidebar from './components/Sidebar.jsx'
import WorkQueue from './components/WorkQueue.jsx'

const EMPTY_FILTERS = { carrier: '', tier: '', type: '' }
// Tabs that have their own link, so /#root-causes opens straight on that page.
const HASHES = { causes: '#root-causes' }
const tabFromHash = () => Object.keys(HASHES).find((k) => HASHES[k] === window.location.hash) || 'queue'

export default function App() {
  const [filters, setFilters] = useState(EMPTY_FILTERS)
  const [data, setData] = useState(null)
  const [status, setStatus] = useState({ state: 'loading', message: '' })
  const [tab, setTab] = useState(tabFromHash)
  const [focus, setFocus] = useState(null) // the fix whose rows the work queue is narrowed to
  const queueRef = useRef(null)

  const [view, setView] = useState('live') // 'live' = real data, 'demo' = the demo copy
  const [version, setVersion] = useState(0) // bumped after a demo change, to read again
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState(null) // what the last demo button did

  const [selectedId, setSelectedId] = useState(null)
  const [detail, setDetail] = useState(null)
  const [detailStatus, setDetailStatus] = useState({ state: 'idle', message: '' })

  const [quarantine, setQuarantine] = useState(null)
  const [quarantineStatus, setQuarantineStatus] = useState({ state: 'idle', message: '' })
  const [actions, setActions] = useState(null)
  const [actionsStatus, setActionsStatus] = useState({ state: 'idle', message: '' })
  const [logVersion, setLogVersion] = useState(0)

  const [causes, setCauses] = useState(null)
  const [causesStatus, setCausesStatus] = useState({ state: 'idle', message: '' })
  const [causesVersion, setCausesVersion] = useState(0)
  const stageRef = useRef(null)
  const sweepRef = useRef(null)

  const demo = view === 'demo'

  // Smooth GSAP screen transition when switching tabs or toggling Live / Demo.
  useEffect(() => runMotion(stageRef.current, (gsap) => {
    gsap.fromTo(stageRef.current,
      { opacity: 0, y: 14 },
      { opacity: 1, y: 0, duration: 0.32, ease: EASE_OUT, clearProps: 'opacity,transform' })
  }), [tab, view])

  useEffect(() => {
    if (!sweepRef.current) return undefined
    return runMotion(sweepRef.current, (gsap) => {
      const tl = gsap.timeline()
      tl.set(sweepRef.current, { transformOrigin: 'left center', scaleX: 0, opacity: 1 })
        .to(sweepRef.current, { scaleX: 1, duration: 0.28, ease: 'power2.out' })
        .to(sweepRef.current, { opacity: 0, duration: 0.22, ease: 'power1.out' })
    })
  }, [tab, view])

  useEffect(() => {
    let live = true
    setStatus({ state: 'loading', message: '' })
    fetchDashboard(filters, demo)
      .then((d) => { if (live) { setData(d); setStatus({ state: 'ready', message: '' }) } })
      .catch((e) => { if (live) setStatus({ state: 'error', message: e.message }) })
    return () => { live = false }
  }, [filters, demo, version])

  useEffect(() => {
    if (selectedId == null) return
    let live = true
    setDetailStatus({ state: 'loading', message: '' })
    setDetail(null)
    fetchException(selectedId, demo)
      .then((d) => { if (live) { setDetail(d); setDetailStatus({ state: 'ready', message: '' }) } })
      .catch((e) => { if (live) setDetailStatus({ state: 'error', message: e.message }) })
    return () => { live = false }
  }, [selectedId, demo])

  // Drop the old rows as soon as the source changes, so live rows are never shown as demo ones.
  useEffect(() => { setQuarantine(null) }, [demo, version])

  useEffect(() => {
    if (tab !== 'quarantine') return
    let live = true
    setQuarantineStatus({ state: 'loading', message: '' })
    fetchQuarantine(demo)
      .then((d) => { if (live) { setQuarantine(d.records); setQuarantineStatus({ state: 'ready', message: '' }) } })
      .catch((e) => { if (live) setQuarantineStatus({ state: 'error', message: e.message }) })
    return () => { live = false }
  }, [tab, demo, version])

  useEffect(() => {
    if (tab !== 'causes' || causes) return
    let live = true
    setCausesStatus({ state: 'loading', message: '' })
    fetchRootCauses()
      .then((d) => { if (live) { setCauses(d); setCausesStatus({ state: 'ready', message: '' }) } })
      .catch((e) => { if (live) setCausesStatus({ state: 'error', message: e.message }) })
    return () => { live = false }
  }, [tab, causes, causesVersion])

  // Keep the address in step with the tab, and follow the back button.
  useEffect(() => {
    const onHash = () => setTab(tabFromHash())
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])
  const openTab = (next) => {
    setTab(next)
    const hash = HASHES[next] || ''
    if (window.location.hash !== hash) history.pushState(null, '', hash || window.location.pathname + window.location.search)
    window.scrollTo(0, 0)
  }

  useEffect(() => {
    let live = true
    fetchActions()
      .then((d) => { if (live) { setActions(d.actions); setActionsStatus({ state: 'ready', message: '' }) } })
      .catch((e) => { if (live) setActionsStatus({ state: 'error', message: e.message }) })
    return () => { live = false }
  }, [version, logVersion])

  const closeDetail = useCallback(() => { setSelectedId(null); setDetail(null) }, [])
  const changeView = (next) => { closeDetail(); setResult(null); setView(next) }

  // Run one demo button: show what happened, then read the figures again.
  const run = async (work) => {
    setBusy(true)
    setResult(null)
    try {
      const { next, shown } = await work()
      closeDetail()
      setView(next)
      setResult(shown)
      setVersion((v) => v + 1)
      return true
    } catch (e) {
      setResult({ title: e.message, error: true })
      return false
    } finally {
      setBusy(false)
      window.scrollTo({ top: 0, behavior: 'smooth' })
    }
  }

  const feed = () => run(async () => {
    const got = await sendFeed()
    return { next: 'demo', shown: { title: 'A dirty batch arrived.', fed: true, before: got.before, after: got.after } }
  })

  const replay = (record, fields) => run(async () => {
    const got = await sendFix(record.source, record.record_hash, fields)
    const title = {
      loaded: 'Replayed and loaded.',
      duplicate: 'Replayed: an identical record is already loaded, so nothing was added.',
      rejected: `Rejected again. ${got.reason}`,
    }[got.outcome] || got.outcome
    return { next: 'demo', shown: { title, before: got.before, after: got.after, error: got.outcome === 'rejected' } }
  })

  const reset = () => run(async () => {
    await sendReset()
    return { next: 'live', shown: { title: 'Demo reset. The three demo tables are empty.' } }
  })

  const act = async (id, action) => {
    const saved = await sendAction(id, action, demo)
    setLogVersion((v) => v + 1)
    return saved
  }

  const changeFilters = (next) => { setFilters(next); if (next.type) setFocus(null) }
  const showFix = (fix) => {
    setFocus(fix)
    if (filters.type) setFilters({ ...filters, type: '' })
    queueRef.current?.scrollIntoView({ behavior: 'smooth' })
  }

  // Only a demo answer carries `data.demo`. Until the figures match the chosen view, show none:
  // demo figures must never sit under the Live label, or the other way round.
  const ready = data && Boolean(data.demo) === demo
  const loading = status.state === 'loading'
  const failed = status.state === 'error'

  const queue = ready ? data.queue.filter((r) => !focus || r.reason === focus.reason) : []
  const at = queue.findIndex((r) => r.id === selectedId)
  const position = at < 0 ? null : { at: at + 1, of: queue.length, prev: at > 0, next: at < queue.length - 1 }

  // Matched on what the exception is about, because its id changes when the report is rebuilt.
  const lastAction = (x) => actions?.find((a) => a.view === view && a.reason === x.reason
    && a.order_id === x.order_id && (a.invoice_id || null) === (x.invoice_id || null))

  return (
    <MotionConfig reducedMotion="user">
      <div className="mx-auto grid max-w-[100rem] grid-cols-1 gap-3 p-3 lg:grid-cols-[14rem_minmax(0,1fr)]">
        <Sidebar
          tab={tab}
          onTab={openTab}
          counts={{ quarantined: ready ? data.kpis.quarantined : null, actions: actions?.length }}
          view={view}
          onView={changeView}
          asOf={ready ? data.as_of : null}
          busy={busy}
          onFeed={feed}
          onReset={reset}
        />

        <main className="relative min-w-0 overflow-x-clip rounded-2xl bg-panel px-4 pb-10 sm:px-8">
          <div ref={sweepRef} aria-hidden="true"
            className={'pointer-events-none absolute inset-x-0 top-0 z-30 h-0.5 opacity-0 ' + (demo ? 'bg-forest' : 'bg-lime')} />
          {ready && tab === 'queue' && (
            <div className="z-20 -mx-4 mb-6 flex min-h-16 flex-wrap items-center justify-between gap-3 rounded-t-2xl bg-panel px-4 py-3 sm:-mx-8 sm:px-8 md:sticky md:top-0">
              <Filters options={data.options} filters={filters} onChange={changeFilters} />
              <p role="status" className="text-sm text-muted">{loading ? 'Updating…' : demo ? 'Demo copy' : ''}</p>
            </div>
          )}
          {!(ready && tab === 'queue') && <div className="h-8" />}

          {(result || (ready && data.demo)) && (
            <DemoReport demo={ready && !loading ? data.demo : null} result={result} onDismiss={() => setResult(null)} />
          )}
          {ready && failed && (
            <p role="alert" className="mb-6 rounded-lg border border-risk/40 px-4 py-3 text-sm text-risk">
              Could not refresh, so the figures below may be out of date. {status.message}
            </p>
          )}

          {!ready && (failed
            ? <Notice error title={`The ${demo ? 'demo' : 'real'} figures could not be loaded.`}
                action={<button type="button" className="btn" onClick={() => setVersion((v) => v + 1)}>Try again</button>}>{status.message}</Notice>
            : <Loading label={`Loading the ${demo ? 'demo' : 'real'} figures…`} />)}

          <div ref={stageRef}>
            {ready && tab === 'queue' && (
              <div aria-busy={loading} className={'transition-opacity ' + (loading ? 'opacity-60' : '')}>
                <Overview money={data.money} kpis={data.kpis} filters={data.filters} options={data.options}
                  onReviewQuarantine={() => openTab('quarantine')} />
                <div className="mt-8">
                  <CarrierTotals rows={data.by_carrier} />
                </div>
                <div className="mt-10">
                  <Flow flow={data.flow} activeType={filters.type} activeReason={focus?.reason}
                    onType={(type) => changeFilters({ ...filters, type })} onFix={showFix} onOpen={setSelectedId} />
                </div>
                <div ref={queueRef} className="mt-14 scroll-mt-20">
                  <WorkQueue queue={queue} selectedId={selectedId} onSelect={setSelectedId} lastAction={lastAction}
                    focus={focus} onClearFocus={() => setFocus(null)} tierPicked={Boolean(filters.tier)} />
                </div>
              </div>
            )}
            {ready && tab === 'quarantine' && (
              <Quarantine records={quarantine} status={quarantineStatus} busy={busy} onReplay={replay} />
            )}
            {ready && tab === 'actions' && <ActionLog actions={actions} status={actionsStatus} />}
            {ready && tab === 'causes' && (
              <RootCauses data={causes} status={causesStatus} demo={demo} onRetry={() => setCausesVersion((v) => v + 1)} />
            )}
          </div>

          <footer className="mt-14 border-t border-line pt-4 text-xs leading-relaxed text-muted">
            Every dollar figure is calculated in Python and SQL. This page only displays them.
            The as-of date and SLA penalty rates are assumptions to confirm with SwiftShip.{' '}
            <a className="underline underline-offset-4 hover:text-ink" href="#root-causes"
              onClick={(e) => { e.preventDefault(); openTab('causes') }}>Read the root causes</a>
          </footer>
        </main>
      </div>

      <DetailPanel
        open={selectedId != null}
        demo={demo}
        row={data?.queue.find((r) => r.id === selectedId)}
        detail={detail?.id === selectedId ? detail : null} // never the last record under the next one's number
        status={detailStatus}
        position={position}
        onStep={(by) => setSelectedId(queue[at + by].id)}
        lastAction={lastAction}
        onClose={closeDetail}
        onAction={act}
      />
    </MotionConfig>
  )
}

// The page's own shape in grey, so nothing jumps when the figures arrive.
function Loading({ label }) {
  return (
    <div role="status">
      <Logo className="mx-auto mb-3 size-10" />
      <p className="text-center text-sm text-muted">{label}</p>
      <div aria-hidden="true" className="animate-pulse">
        <div className="mx-auto mt-4 h-20 w-80 max-w-full rounded-xl bg-wash" />
        <div className="mt-16 grid grid-cols-2 gap-4 lg:grid-cols-4">{[0, 1, 2, 3].map((i) => <div key={i} className="h-40 rounded-xl bg-wash" />)}</div>
        <div className="mt-16 space-y-3">{[0, 1, 2, 3, 4].map((i) => <div key={i} className="h-12 rounded-lg bg-wash" />)}</div>
      </div>
    </div>
  )
}

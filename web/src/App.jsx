import { useCallback, useEffect, useState } from 'react'
import {
  fetchActions, fetchDashboard, fetchException, fetchQuarantine, sendAction, sendFeed, sendFix, sendReset,
} from './api.js'
import ActionLog from './components/ActionLog.jsx'
import DemoBar from './components/DemoBar.jsx'
import Filters from './components/Filters.jsx'
import MoneyCards from './components/MoneyCards.jsx'
import Kpis from './components/Kpis.jsx'
import WorkQueue from './components/WorkQueue.jsx'
import Quarantine from './components/Quarantine.jsx'
import DetailPanel from './components/DetailPanel.jsx'
import Flow from './components/Flow.jsx'

const EMPTY_FILTERS = { carrier: '', tier: '', type: '' }

export default function App() {
  const [filters, setFilters] = useState(EMPTY_FILTERS)
  const [data, setData] = useState(null)
  const [status, setStatus] = useState({ state: 'loading', message: '' })
  const [tab, setTab] = useState('queue')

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

  const demo = view === 'demo'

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
    return { next: 'demo', shown: { title: 'A dirty batch arrived.', before: got.before, after: got.after } }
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

  if (status.state === 'loading' && !data) {
    return <Shell><p className="text-muted">Loading the report…</p></Shell>
  }
  if (status.state === 'error' && !data) {
    return (
      <Shell>
        <div className="rounded-lg border border-line bg-white p-6">
          <p className="font-medium text-risk">Report unavailable.</p>
          <p className="mt-1 text-sm text-muted">{status.message}</p>
        </div>
      </Shell>
    )
  }

  // Only a demo answer carries `data.demo`. Until the figures match the chosen view, show none:
  // demo figures must never sit under the Live label, or the other way round.
  const wrongSource = Boolean(data.demo) !== demo

  return (
    <Shell asOf={data.as_of} refreshing={status.state === 'loading'}>
      <DemoBar
        view={view}
        onView={changeView}
        demo={data.demo}
        refreshing={status.state === 'loading'}
        result={result}
        busy={busy}
        onFeed={feed}
        onReset={reset}
      />
      {wrongSource ? (
        <p role="status" className={'rounded-lg border border-line bg-white p-6 text-sm ' + (status.state === 'error' ? 'text-risk' : 'text-muted')}>
          {status.state === 'error'
            ? `The ${demo ? 'demo' : 'real'} figures could not be loaded. ${status.message}`
            : `Loading the ${demo ? 'demo' : 'real'} figures…`}
        </p>
      ) : (
        <>
          {status.state === 'error' && (
            <p role="alert" className="mb-4 rounded-lg border border-line bg-white p-4 text-sm text-risk">
              Could not refresh, so the figures below may be out of date. {status.message}
            </p>
          )}
          <MoneyCards money={data.money} />
          <Kpis kpis={data.kpis} />

          <Filters options={data.options} filters={filters} onChange={setFilters} />

          <div className="mt-6 flex gap-1 border-b border-line" role="tablist">
            <TabButton active={tab === 'queue'} onClick={() => setTab('queue')}>
              Work queue
            </TabButton>
            <TabButton active={tab === 'quarantine'} onClick={() => setTab('quarantine')}>
              Quarantine ({data.kpis.quarantined})
            </TabButton>
            <TabButton active={tab === 'actions'} onClick={() => setTab('actions')}>
              Action log{actions ? ` (${actions.length})` : ''}
            </TabButton>
          </div>

          {tab === 'queue' && <WorkQueue queue={data.queue} selectedId={selectedId} onSelect={setSelectedId} />}
          {tab === 'quarantine' && (
            <Quarantine records={quarantine} status={quarantineStatus} busy={busy} onReplay={replay} />
          )}
          {tab === 'actions' && <ActionLog actions={actions} status={actionsStatus} />}

          <Flow flow={data.flow} />
        </>
      )}

      <DetailPanel
        open={selectedId != null}
        detail={detail}
        status={detailStatus}
        onClose={closeDetail}
        onAction={act}
      />
    </Shell>
  )
}

function Shell({ children, asOf, refreshing }) {
  return (
    <div className="mx-auto max-w-6xl px-4 py-8">
      <header className="mb-6">
        <h1 className="text-2xl font-semibold tracking-tight">SwiftShip reconciliation</h1>
        <p className="mt-1 text-sm text-muted">
          ERP, carrier tracking and billing, reconciled.{' '}
          {asOf && <>As of {asOf}.</>}{' '}
          {refreshing && <span className="text-muted">Updating…</span>}
        </p>
        <p className="mt-1 text-xs text-muted">
          Every dollar figure is calculated in Python and SQL. This page only displays them.{' '}
          The as-of date and SLA penalty rates are assumptions to confirm with SwiftShip.{' '}
          <a className="underline" href="/docs/root-causes.md">Root causes</a>
        </p>
      </header>
      {children}
    </div>
  )
}

function TabButton({ active, onClick, children }) {
  return (
    <button
      type="button"
      role="tab"
      aria-selected={active}
      onClick={onClick}
      className={
        'px-4 py-2 text-sm font-medium -mb-px border-b-2 ' +
        (active
          ? 'border-ink text-ink'
          : 'border-transparent text-muted hover:text-ink')
      }
    >
      {children}
    </button>
  )
}

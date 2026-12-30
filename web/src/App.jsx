import { useCallback, useEffect, useState } from 'react'
import { fetchDashboard, fetchException, fetchQuarantine } from './api.js'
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

  const [selectedId, setSelectedId] = useState(null)
  const [detail, setDetail] = useState(null)
  const [detailStatus, setDetailStatus] = useState({ state: 'idle', message: '' })

  const [quarantine, setQuarantine] = useState(null)
  const [quarantineStatus, setQuarantineStatus] = useState({ state: 'idle', message: '' })

  useEffect(() => {
    let live = true
    setStatus({ state: 'loading', message: '' })
    fetchDashboard(filters)
      .then((d) => { if (live) { setData(d); setStatus({ state: 'ready', message: '' }) } })
      .catch((e) => { if (live) setStatus({ state: 'error', message: e.message }) })
    return () => { live = false }
  }, [filters])

  useEffect(() => {
    if (selectedId == null) return
    let live = true
    setDetailStatus({ state: 'loading', message: '' })
    setDetail(null)
    fetchException(selectedId)
      .then((d) => { if (live) { setDetail(d); setDetailStatus({ state: 'ready', message: '' }) } })
      .catch((e) => { if (live) setDetailStatus({ state: 'error', message: e.message }) })
    return () => { live = false }
  }, [selectedId])

  const openQuarantine = useCallback(() => {
    setTab('quarantine')
    if (quarantine || quarantineStatus.state === 'loading') return
    setQuarantineStatus({ state: 'loading', message: '' })
    fetchQuarantine()
      .then((d) => { setQuarantine(d.records); setQuarantineStatus({ state: 'ready', message: '' }) })
      .catch((e) => setQuarantineStatus({ state: 'error', message: e.message }))
  }, [quarantine, quarantineStatus.state])

  const closeDetail = useCallback(() => { setSelectedId(null); setDetail(null) }, [])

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

  return (
    <Shell asOf={data.as_of} refreshing={status.state === 'loading'}>
      <MoneyCards money={data.money} />
      <Kpis kpis={data.kpis} />

      <Filters options={data.options} filters={filters} onChange={setFilters} />

      <div className="mt-6 flex gap-1 border-b border-line" role="tablist">
        <TabButton active={tab === 'queue'} onClick={() => setTab('queue')}>
          Work queue
        </TabButton>
        <TabButton active={tab === 'quarantine'} onClick={openQuarantine}>
          Quarantine ({data.kpis.quarantined})
        </TabButton>
      </div>

      {tab === 'queue' ? (
        <WorkQueue queue={data.queue} selectedId={selectedId} onSelect={setSelectedId} />
      ) : (
        <Quarantine records={quarantine} status={quarantineStatus} />
      )}

      <Flow flow={data.flow} />

      <DetailPanel
        open={selectedId != null}
        detail={detail}
        status={detailStatus}
        onClose={closeDetail}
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

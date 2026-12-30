// Carrier, tier and exception type. Carrier and tier change every figure except the
// quarantined count; exception type changes the money at risk and the work queue only.

export default function Filters({ options, filters, onChange }) {
  const set = (key) => (e) => onChange({ ...filters, [key]: e.target.value })
  const any = filters.carrier || filters.tier || filters.type

  return (
    <section aria-label="Filters" className="flex flex-wrap items-center gap-2">
      <Select label="Carrier" value={filters.carrier} onChange={set('carrier')}>
        <option value="">All carriers</option>
        {options.carriers.map((c) => <option key={c} value={c}>{c}</option>)}
      </Select>
      <Select label="Customer tier" value={filters.tier} onChange={set('tier')}>
        <option value="">All tiers</option>
        {options.tiers.map((t) => <option key={t} value={t}>{t}</option>)}
      </Select>
      <Select label="Exception type" value={filters.type} onChange={set('type')}>
        <option value="">All types</option>
        {options.types.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
      </Select>
      {any && (
        <button type="button" onClick={() => onChange({ carrier: '', tier: '', type: '' })}
          className="px-2 py-2 text-sm text-muted underline underline-offset-4 hover:text-ink">
          Clear
        </button>
      )}
    </section>
  )
}

// A chosen filter turns dark, so an active one is never overlooked.
function Select({ label, value, onChange, children }) {
  return (
    <select
      aria-label={label}
      value={value}
      onChange={onChange}
      className={'h-10 rounded-lg border px-2.5 text-sm font-medium transition-colors ' +
        (value ? 'border-forest bg-forest text-panel' : 'border-line-2 bg-panel hover:border-ink')}
    >
      {children}
    </select>
  )
}

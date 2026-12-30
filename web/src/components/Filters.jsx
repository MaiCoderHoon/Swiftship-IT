// Carrier, tier and exception type. Carrier and tier change every figure except the
// quarantined count; exception type changes the money cards and the work queue only.

export default function Filters({ options, filters, onChange }) {
  const set = (key) => (e) => onChange({ ...filters, [key]: e.target.value })
  const any = filters.carrier || filters.tier || filters.type

  return (
    <section aria-label="Filters" className="mt-6 flex flex-wrap items-end gap-3">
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
        <button
          type="button"
          onClick={() => onChange({ carrier: '', tier: '', type: '' })}
          className="rounded-lg border border-line bg-white px-3 py-2 text-sm text-muted hover:text-ink"
        >
          Clear
        </button>
      )}

      {filters.tier && (
        <p className="w-full text-xs text-muted">
          Orphan records have no customer tier, so a tier filter hides them.
        </p>
      )}
    </section>
  )
}

function Select({ label, value, onChange, children }) {
  return (
    <label className="flex flex-col gap-1 text-sm">
      <span className="text-xs uppercase tracking-wide text-muted">{label}</span>
      <select
        value={value}
        onChange={onChange}
        className="rounded-lg border border-line bg-white px-3 py-2 text-sm"
      >
        {children}
      </select>
    </label>
  )
}

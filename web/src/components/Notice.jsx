// Loading, empty and error messages all look the same everywhere.

export default function Notice({ title, children, error, action }) {
  return (
    <div role={error ? 'alert' : 'status'} className="rounded-xl border border-dashed border-line-2 px-6 py-10 text-center">
      <p className={'font-medium ' + (error ? 'text-risk' : '')}>{title}</p>
      {children && <p className="mx-auto mt-1 max-w-md text-sm text-muted">{children}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

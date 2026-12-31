// Every call returns ready-made text from the server. The dashboard never does money math.
// `demo` asks for the demo copy (real data plus the visitor changes) instead of the real data.

async function request(path, options) {
  const res = await fetch(path, options)
  if (!res.ok) {
    let message = `HTTP ${res.status}`
    try {
      const body = await res.json()
      if (body && typeof body.detail === 'string') message = body.detail
    } catch {
      // keep the status-code message
    }
    const error = new Error(message)
    error.status = res.status
    throw error
  }
  return res.json()
}

const post = (path, body) => request(path, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: body ? JSON.stringify(body) : undefined,
})

export function fetchDashboard({ carrier, tier, type }, demo) {
  const params = new URLSearchParams()
  if (carrier) params.set('carrier', carrier)
  if (tier) params.set('tier', tier)
  if (type) params.set('type', type)
  if (demo) params.set('demo', 'true')
  const query = params.toString()
  return request(`/api/dashboard${query ? `?${query}` : ''}`)
}

export const fetchException = (id, demo) => request(`/api/exceptions/${id}${demo ? '?demo=true' : ''}`)
export const fetchDiagnosis = (id, demo) => request(`/api/exceptions/${id}/diagnosis${demo ? '?demo=true' : ''}`)
export const fetchQuarantine = (demo) => request(`/api/quarantine${demo ? '?demo=true' : ''}`)
export const fetchActions = () => request('/api/demo/actions')
export const fetchRootCauses = () => request('/api/root-causes')

export const sendFeed = () => post('/api/demo/feed')
export const sendFix = (source, recordHash, fields) =>
  post('/api/demo/fix', { source, record_hash: recordHash, fields })
export const sendAction = (id, action, demo) => post('/api/demo/actions', { exception_id: id, action, demo })
export const sendReset = () => post('/api/demo/reset')

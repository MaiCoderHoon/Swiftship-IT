// Every call returns ready-made text from the server. The dashboard never does money math.

async function get(path) {
  const res = await fetch(path)
  if (!res.ok) {
    let message = `HTTP ${res.status}`
    try {
      const body = await res.json()
      if (body && body.detail) message = body.detail
    } catch {
      // keep the status-code message
    }
    const error = new Error(message)
    error.status = res.status
    throw error
  }
  return res.json()
}

export function fetchDashboard({ carrier, tier, type }) {
  const params = new URLSearchParams()
  if (carrier) params.set('carrier', carrier)
  if (tier) params.set('tier', tier)
  if (type) params.set('type', type)
  const query = params.toString()
  return get(`/api/dashboard${query ? `?${query}` : ''}`)
}

export function fetchException(id) {
  return get(`/api/exceptions/${id}`)
}

export function fetchQuarantine() {
  return get('/api/quarantine')
}

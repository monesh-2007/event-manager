class ApiError extends Error {
  constructor(message, status) {
    super(message)
    this.status = status
  }
}

function describe(detail) {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail
      .map((d) => {
        const field = (d.loc || []).filter((p) => p !== 'body').join('.')
        return field ? `${field}: ${d.msg.replace(/^Value error, /, '')}` : d.msg
      })
      .join('\n')
  }
  return 'Something went wrong.'
}

async function request(path, options) {
  let res
  try {
    res = await fetch(path, { headers: { 'Content-Type': 'application/json' }, ...options })
  } catch {
    throw new ApiError('Cannot reach the server. Check that the backend is running.', 0)
  }
  if (!res.ok) {
    let detail
    try {
      detail = (await res.json()).detail
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(describe(detail) || `Request failed (${res.status})`, res.status)
  }
  return res.json()
}

export const api = {
  health: () => request('/api/health'),
  listEvents: () => request('/api/events?limit=8'),
  getEvent: (id) => request(`/api/events/${id}`),
  createEvent: (body) => request('/api/events', { method: 'POST', body: JSON.stringify(body) }),
}

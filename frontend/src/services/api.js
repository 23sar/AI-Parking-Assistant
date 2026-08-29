/**
 * API service layer.
 * All backend calls live here — components never call fetch() directly.
 */

const BASE = '/api'

async function apiFetch(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || `HTTP ${res.status}`)
  }
  return res.json()
}

// ── Lots ──────────────────────────────────────────────────────────────────
export const getAllLots  = ()       => apiFetch('/parking/lots')
export const getLot     = (lotId)  => apiFetch(`/parking/lots/${lotId}`)

// ── Pricing ───────────────────────────────────────────────────────────────
export const getPricing = (lotId)  => apiFetch(`/pricing/${lotId}`)
export const explainPrice = (lotId) => apiFetch(`/pricing/${lotId}/explain`)

// ── Recommendation ────────────────────────────────────────────────────────
export const getRecommendation = (lat, lon, mode = 'best_value', radius = 5.0) =>
  apiFetch('/recommendation', {
    method: 'POST',
    body: JSON.stringify({ latitude: lat, longitude: lon, mode, radius_km: radius }),
  })

// ── Comparison ────────────────────────────────────────────────────────────
export const compareLots = (lotIds) =>
  apiFetch('/compare', {
    method: 'POST',
    body: JSON.stringify({ lot_ids: lotIds }),
  })

// ── Assistant ─────────────────────────────────────────────────────────────
export const chatWithAssistant = (messages, userLat = null, userLon = null, radius = 5.0) =>
  apiFetch('/assistant', {
    method: 'POST',
    body: JSON.stringify({
      messages,
      user_lat: userLat,
      user_lon: userLon,
      radius_km: radius,
    }),
  })

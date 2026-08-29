/**
 * RecommendationPanel — shown in the left sidebar above the lot list.
 * Mode selector + best recommendation card.
 */
import React, { useState, useEffect } from 'react'
import { getRecommendation } from '../services/api'

const MODES = [
  { id: 'best_value',     label: 'Best Value' },
  { id: 'cheapest',       label: 'Cheapest'   },
  { id: 'closest',        label: 'Closest'    },
  { id: 'most_available', label: 'Most Free'  },
]

// Default to the cluster centre of the 13 lots (excluding BHMMBMMBX01 outlier)
const DEFAULT_LAT = 26.141
const DEFAULT_LON = 91.732

export default function RecommendationPanel({ userLocation, onSelectLot }) {
  const [mode,       setMode]       = useState('best_value')
  const [result,     setResult]     = useState(null)
  const [loading,    setLoading]    = useState(false)
  const [error,      setError]      = useState(null)

  const lat = userLocation?.lat ?? DEFAULT_LAT
  const lon = userLocation?.lon ?? DEFAULT_LON

  useEffect(() => {
    setLoading(true)
    getRecommendation(lat, lon, mode, 5.0)
      .then(data => { setResult(data); setError(null) })
      .catch(err  => setError(err.message))
      .finally(() => setLoading(false))
  }, [mode, lat, lon])

  const rec = result?.recommended

  return (
    <div style={{ borderBottom: '1px solid var(--border)' }}>
      {/* Mode selector */}
      <div className="mode-bar">
        {MODES.map(m => (
          <button
            key={m.id}
            className={`btn btn-ghost ${mode === m.id ? 'active' : ''}`}
            style={{ fontSize: 12, padding: '5px 10px' }}
            onClick={() => setMode(m.id)}
          >
            {m.label}
          </button>
        ))}
      </div>

      {/* Recommendation card */}
      <div style={{ padding: '8px 10px 12px' }}>
        {loading && (
          <div className="card" style={{ padding: 14, textAlign: 'center' }}>
            <span className="text-muted text-sm">Computing…</span>
          </div>
        )}
        {error && (
          <div className="card" style={{ padding: 14 }}>
            <span style={{ color: 'var(--accent-red)', fontSize: 12 }}>⚠ {error}</span>
          </div>
        )}
        {!loading && !error && rec && (
          <div
            className="card selected"
            style={{ padding: 14, cursor: 'pointer' }}
            onClick={() => onSelectLot({ lot_id: rec.lot_id, latitude: DEFAULT_LAT, longitude: DEFAULT_LON })}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
              <div>
                <div style={{ fontSize: 10, color: 'var(--text-muted)', marginBottom: 3, textTransform: 'uppercase', letterSpacing: 0.5 }}>
                  Top {mode.replace('_', ' ')}
                </div>
                <div style={{ fontWeight: 700, fontSize: 15 }}>{rec.lot_id}</div>
              </div>
              <div style={{ textAlign: 'right' }}>
                <div style={{
                  fontFamily: 'var(--font-mono)', fontSize: 20, fontWeight: 700,
                  color: rec.final_price < 9 ? 'var(--accent-green)'
                       : rec.final_price < 15 ? 'var(--accent-amber)'
                       : 'var(--accent-red)'
                }}>
                  ${rec.final_price.toFixed(2)}
                </div>
                <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                  score {rec.score.toFixed(3)}
                </div>
              </div>
            </div>

            <div style={{
              display: 'flex', gap: 12, marginTop: 10,
              fontSize: 12, color: 'var(--text-secondary)'
            }}>
              <span>{Math.round(rec.occupancy_rate * 100)}% full</span>
              <span>·</span>
              <span>{rec.availability_pct.toFixed(0)}% free</span>
              <span>·</span>
              <span>{rec.distance_m < 1000
                ? `${rec.distance_m.toFixed(0)}m`
                : `${(rec.distance_m / 1000).toFixed(1)}km`} away</span>
            </div>

            {rec.reason_codes?.length > 0 && (
              <div style={{ display: 'flex', gap: 6, marginTop: 8, flexWrap: 'wrap' }}>
                {rec.reason_codes.slice(0, 4).map(code => {
                  const colorMap = {
                    low_occupancy: 'tag-green', very_cheap: 'tag-green', no_queue: 'tag-green',
                    moderate_occupancy: 'tag-amber', competitive_price: 'tag-blue',
                    very_close: 'tag-blue', short_distance: 'tag-blue',
                    high_occupancy: 'tag-red', near_capacity: 'tag-red', long_queue: 'tag-red',
                  }
                  return (
                    <span key={code} className={`tag ${colorMap[code] || 'tag-blue'}`}>
                      {code.replace(/_/g, ' ')}
                    </span>
                  )
                })}
              </div>
            )}

            {result?.total_eligible > 1 && (
              <div style={{ marginTop: 10, fontSize: 11, color: 'var(--text-muted)' }}>
                {result.total_eligible} lots evaluated
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}

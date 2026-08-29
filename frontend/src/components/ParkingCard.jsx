/**
 * ParkingCard — left sidebar lot entry.
 * Shows price badge, occupancy bar, queue, traffic, and rerouting badge.
 */
import React from 'react'

const REASON_LABELS = {
  low_occupancy:    { label: 'Low traffic', cls: 'tag-green'  },
  moderate_occupancy:{ label: 'Moderate',   cls: 'tag-amber'  },
  high_occupancy:   { label: 'High demand', cls: 'tag-red'    },
  near_capacity:    { label: 'Near full',   cls: 'tag-red'    },
  very_cheap:       { label: 'Best price',  cls: 'tag-green'  },
  competitive_price:{ label: 'Fair price',  cls: 'tag-blue'   },
  expensive:        { label: 'Premium',     cls: 'tag-purple'  },
  no_queue:         { label: 'No queue',    cls: 'tag-green'  },
  short_queue:      { label: 'Short queue', cls: 'tag-amber'  },
  long_queue:       { label: 'Long queue',  cls: 'tag-red'    },
  very_close:       { label: 'Nearby',      cls: 'tag-blue'   },
}

function priceClass(price) {
  if (price < 9)  return 'price-low'
  if (price < 15) return 'price-medium'
  return 'price-high'
}

function occClass(rate) {
  if (rate < 0.5) return 'occ-low'
  if (rate < 0.8) return 'occ-medium'
  return 'occ-high'
}

export default function ParkingCard({ lot, selected, onClick, ranked }) {
  const occ     = lot.occupancy_rate ?? (lot.occupancy / lot.capacity)
  const occPct  = Math.round(occ * 100)
  const price   = lot.final_price ?? lot.model3_price

  return (
    <div
      className={`card lot-card ${selected ? 'selected' : ''}`}
      onClick={() => onClick(lot)}
    >
      <div className="lot-card-header">
        <div>
          {ranked && (
            <div className="flex items-center gap-1 mb-1">
              <span className="tag tag-blue">#{ranked.rank}</span>
              <span className="text-xs text-muted" style={{ fontFamily: 'var(--font-mono)' }}>
                score {ranked.score.toFixed(3)}
              </span>
            </div>
          )}
          <div className="font-semibold" style={{ fontSize: 14 }}>
            {lot.lot_id.slice(0, 12)}
          </div>
          <div className="lot-id">{lot.lot_id}</div>
        </div>
        <div className={`price-badge ${priceClass(price)}`}>
          ${price?.toFixed(2)}
        </div>
      </div>

      {/* Occupancy bar */}
      <div className="occ-bar-track">
        <div
          className={`occ-bar-fill ${occClass(occ)}`}
          style={{ width: `${occPct}%` }}
        />
      </div>

      <div className="lot-metrics">
        <span>{occPct}% full</span>
        <span>·</span>
        <span>Q: {lot.queue_length}</span>
        <span>·</span>
        <span style={{ textTransform: 'capitalize' }}>{lot.traffic}</span>
        {lot.reroute_to && (
          <>
            <span>·</span>
            <span className="tag tag-amber" style={{ fontSize: 10 }}>↪ reroute</span>
          </>
        )}
      </div>

      {/* Reason codes */}
      {ranked?.reason_codes?.length > 0 && (
        <div className="flex gap-1 mt-2" style={{ flexWrap: 'wrap' }}>
          {ranked.reason_codes.slice(0, 3).map(code => {
            const info = REASON_LABELS[code]
            return info ? (
              <span key={code} className={`tag ${info.cls}`}>{info.label}</span>
            ) : null
          })}
        </div>
      )}
    </div>
  )
}

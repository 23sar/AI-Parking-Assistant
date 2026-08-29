/**
 * Map component using React-Leaflet.
 * Shows all 14 lots as coloured markers.
 * Clicking a marker selects the lot.
 */
import React, { useEffect, useRef } from 'react'
import { MapContainer, TileLayer, Marker, Popup, useMap } from 'react-leaflet'
import L from 'leaflet'

// Fix Leaflet default icon broken in Vite
delete L.Icon.Default.prototype._getIconUrl
L.Icon.Default.mergeOptions({
  iconRetinaUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png',
  iconUrl:       'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png',
  shadowUrl:     'https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png',
})

function priceColor(price) {
  if (price < 9)  return '#10b981'
  if (price < 14) return '#f59e0b'
  return '#ef4444'
}

function createParkingIcon(lot) {
  const price = lot.final_price ?? lot.model3_price ?? 10
  const color = priceColor(price)
  const label = `$${price.toFixed(0)}`

  const html = `
    <div class="parking-marker" style="background:${color};">
      <div class="parking-marker-inner">${label}</div>
    </div>`

  return L.divIcon({
    html,
    className:   '',
    iconSize:    [38, 38],
    iconAnchor:  [19, 38],
    popupAnchor: [0, -40],
  })
}

function MapController({ selectedLot }) {
  const map = useMap()
  useEffect(() => {
    if (selectedLot) {
      map.setView([selectedLot.latitude, selectedLot.longitude], 16, { animate: true })
    }
  }, [selectedLot, map])
  return null
}

export default function ParkingMap({ lots, selectedLot, onLotSelect }) {
  // Compute map center from lots or fallback to Guwahati cluster
  const center = lots.length > 0
    ? [
        lots.reduce((s, l) => s + l.latitude, 0)  / lots.length,
        lots.reduce((s, l) => s + l.longitude, 0) / lots.length,
      ]
    : [26.14, 91.73]

  return (
    <MapContainer
      center={center}
      zoom={15}
      style={{ width: '100%', height: '100%' }}
      zoomControl={false}
    >
      <TileLayer
        url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
        maxZoom={19}
      />

      <MapController selectedLot={selectedLot} />

      {lots.map(lot => {
        const price = lot.final_price ?? lot.model3_price ?? 10
        const occ   = Math.round((lot.occupancy_rate ?? 0) * 100)
        const isSelected = selectedLot?.lot_id === lot.lot_id

        return (
          <Marker
            key={lot.lot_id}
            position={[lot.latitude, lot.longitude]}
            icon={createParkingIcon(lot)}
            eventHandlers={{ click: () => onLotSelect(lot) }}
            zIndexOffset={isSelected ? 1000 : 0}
          >
            <Popup>
              <div style={{ minWidth: 180 }}>
                <div style={{ fontWeight: 700, fontSize: 14, marginBottom: 6 }}>
                  {lot.lot_id}
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                  <span style={{ color: '#94a3b8', fontSize: 12 }}>Current price</span>
                  <strong style={{ color: priceColor(price), fontFamily: 'monospace' }}>
                    ${price.toFixed(2)}
                  </strong>
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                  <span style={{ color: '#94a3b8', fontSize: 12 }}>Occupancy</span>
                  <span style={{ fontSize: 12 }}>{occ}%</span>
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                  <span style={{ color: '#94a3b8', fontSize: 12 }}>Queue</span>
                  <span style={{ fontSize: 12 }}>{lot.queue_length}</span>
                </div>
                {lot.reroute_to && (
                  <div style={{
                    marginTop: 8, padding: '4px 8px',
                    background: 'rgba(245,158,11,0.12)',
                    borderRadius: 6, fontSize: 11, color: '#f59e0b'
                  }}>
                    ↪ Rerouting to {lot.reroute_to}
                  </div>
                )}
                <button
                  onClick={() => onLotSelect(lot)}
                  style={{
                    marginTop: 10, width: '100%', padding: '6px',
                    background: '#3b82f6', color: 'white', border: 'none',
                    borderRadius: 6, cursor: 'pointer', fontSize: 12, fontWeight: 600,
                  }}
                >
                  View Details
                </button>
              </div>
            </Popup>
          </Marker>
        )
      })}
    </MapContainer>
  )
}

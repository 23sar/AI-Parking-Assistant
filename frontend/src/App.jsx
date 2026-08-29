/**
 * App.jsx — root layout assembling all components.
 */
import React, { useState, useCallback } from 'react'
import { useParkingData } from './hooks/useParkingData'
import ParkingMap from './components/Map'
import ParkingCard from './components/ParkingCard'
import RecommendationPanel from './components/RecommendationPanel'
import AIAssistant from './components/AIAssistant'

export default function App() {
  const { lots, loading, error, lastUpdate, wsConnected } = useParkingData()
  const [selectedLot, setSelectedLot] = useState(null)
  const [filter,      setFilter]      = useState('')

  const handleSelectLot = useCallback((lot) => {
    const full = lots.find(l => l.lot_id === lot.lot_id) || lot
    setSelectedLot(full)
  }, [lots])

  const filteredLots = lots.filter(l =>
    l.lot_id.toLowerCase().includes(filter.toLowerCase())
  )

  const formatTime = (iso) => {
    if (!iso) return ''
    try { return new Date(iso).toLocaleTimeString() } catch { return '' }
  }

  return (
    <div className="app-layout">

      {/* ── Top Bar ─────────────────────────────────────────────────── */}
      <header className="top-bar">
        <div className="brand">
          <div className="brand-dot" />
          SmartPark
          <span style={{ color: 'var(--text-muted)', fontWeight: 400, fontSize: 14 }}>
            AI Parking Assistant
          </span>
        </div>

        <div style={{ flex: 1, maxWidth: 280 }}>
          <input
            type="text"
            placeholder="Search lot ID…"
            value={filter}
            onChange={e => setFilter(e.target.value)}
            style={{
              width: '100%',
              background: 'var(--bg-elevated)',
              border: '1px solid var(--border)',
              borderRadius: 8,
              padding: '7px 12px',
              color: 'var(--text-primary)',
              fontSize: 13,
              outline: 'none',
              fontFamily: 'var(--font-sans)',
            }}
          />
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          {wsConnected && (
            <div className="live-badge">
              <div className="live-dot" />
              Live  {lastUpdate && `· ${formatTime(lastUpdate)}`}
            </div>
          )}
          <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>
            {lots.length} lots · {lots.filter(l => (l.occupancy_rate ?? 0) < 0.9).length} available
          </div>
        </div>
      </header>

      {/* ── Left Sidebar — Lots List ─────────────────────────────────── */}
      <aside className="sidebar-left">
        <RecommendationPanel
          userLocation={null}
          onSelectLot={handleSelectLot}
        />
        <div className="section-header">Parking Lots</div>

        {loading && (
          <div style={{ padding: 20, textAlign: 'center', color: 'var(--text-muted)', fontSize: 13 }}>
            Connecting to live feed…
          </div>
        )}
        {error && (
          <div style={{ padding: 16, color: 'var(--accent-red)', fontSize: 12 }}>
            ⚠ {error}
          </div>
        )}

        {filteredLots.map(lot => (
          <ParkingCard
            key={lot.lot_id}
            lot={lot}
            selected={selectedLot?.lot_id === lot.lot_id}
            onClick={handleSelectLot}
          />
        ))}
      </aside>

      {/* ── Centre — Map ─────────────────────────────────────────────── */}
      <main className="map-area">
        {lots.length > 0 && (
          <ParkingMap
            lots={lots}
            selectedLot={selectedLot}
            onLotSelect={handleSelectLot}
          />
        )}

        {/* Overlay when no data */}
        {lots.length === 0 && !loading && (
          <div style={{
            position: 'absolute', inset: 0, display: 'flex',
            alignItems: 'center', justifyContent: 'center',
            flexDirection: 'column', gap: 12,
          }}>
            <div style={{ fontSize: 48 }}>🅿</div>
            <div style={{ color: 'var(--text-muted)', fontSize: 14 }}>
              Waiting for backend…
            </div>
            <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>
              Make sure FastAPI is running on port 8000
            </div>
          </div>
        )}

        {/* Selected lot overlay */}
        {selectedLot && (
          <div style={{
            position: 'absolute', top: 12, left: '50%', transform: 'translateX(-50%)',
            background: 'var(--bg-elevated)',
            border: '1px solid var(--accent-blue)',
            borderRadius: 'var(--radius-md)',
            padding: '10px 16px',
            boxShadow: 'var(--shadow-glow)',
            zIndex: 1000,
            display: 'flex',
            alignItems: 'center',
            gap: 16,
            minWidth: 320,
          }}>
            <div>
              <div style={{ fontWeight: 700, fontSize: 14 }}>{selectedLot.lot_id}</div>
              <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                {Math.round((selectedLot.occupancy_rate ?? 0) * 100)}% full ·
                Q: {selectedLot.queue_length} ·
                {selectedLot.traffic}
              </div>
            </div>
            <div style={{ marginLeft: 'auto', textAlign: 'right' }}>
              <div style={{
                fontFamily: 'var(--font-mono)', fontSize: 22, fontWeight: 700,
                color: selectedLot.final_price < 9 ? 'var(--accent-green)'
                     : selectedLot.final_price < 14 ? 'var(--accent-amber)'
                     : 'var(--accent-red)',
              }}>
                ${(selectedLot.final_price ?? 10).toFixed(2)}
              </div>
              <div style={{ fontSize: 10, color: 'var(--text-muted)' }}>
                M1:${selectedLot.model1_price?.toFixed(2)} ·
                M2:${selectedLot.model2_price?.toFixed(2)} ·
                M3:${selectedLot.model3_price?.toFixed(2)}
              </div>
            </div>
            {selectedLot.reroute_to && (
              <div style={{
                padding: '4px 10px',
                background: 'rgba(245,158,11,0.12)',
                border: '1px solid rgba(245,158,11,0.3)',
                borderRadius: 99, fontSize: 11, color: 'var(--accent-amber)',
              }}>
                ↪ {selectedLot.reroute_to}
              </div>
            )}
            <button
              onClick={() => setSelectedLot(null)}
              style={{
                background: 'none', border: 'none', color: 'var(--text-muted)',
                cursor: 'pointer', fontSize: 16, padding: 0, lineHeight: 1,
              }}
            >
              ✕
            </button>
          </div>
        )}
      </main>

      {/* ── Right Sidebar — AI Assistant ─────────────────────────────── */}
      <aside className="sidebar-right">
        <AIAssistant selectedLot={selectedLot} userLocation={null} />
      </aside>

    </div>
  )
}

/**
 * useParkingData — fetches initial lot data and merges WebSocket updates.
 */
import { useState, useEffect, useCallback, useRef } from 'react'
import { getAllLots } from '../services/api'
import { useWebSocket } from './useWebSocket'

export function useParkingData() {
  const [lots,       setLots]       = useState([])
  const [loading,    setLoading]    = useState(true)
  const [error,      setError]      = useState(null)
  const [lastUpdate, setLastUpdate] = useState(null)
  const [wsConnected, setWsConnected] = useState(false)

  // Fetch initial state
  useEffect(() => {
    getAllLots()
      .then(data => {
        setLots(data.lots || [])
        setLoading(false)
        setError(null)
      })
      .catch(err => {
        setError(err.message)
        setLoading(false)
      })
  }, [])

  // Merge WebSocket updates into lot list
  const handleWsUpdate = useCallback((updatedLots, timestamp) => {
    setWsConnected(true)
    setLots(updatedLots)
    setLastUpdate(timestamp)
  }, [])

  useWebSocket(handleWsUpdate)

  const getLotById = useCallback(
    (id) => lots.find(l => l.lot_id === id),
    [lots]
  )

  return { lots, loading, error, lastUpdate, wsConnected, getLotById }
}

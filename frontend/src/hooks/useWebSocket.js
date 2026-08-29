/**
 * useWebSocket — connects to /ws/parking and updates lot state
 * whenever the backend pushes a real state update.
 */
import { useEffect, useRef, useCallback } from 'react'

export function useWebSocket(onUpdate) {
  const wsRef        = useRef(null)
  const reconnectRef = useRef(null)

  const connect = useCallback(() => {
    const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws'
    const ws = new WebSocket(`${protocol}://${window.location.host}/ws/parking`)
    wsRef.current = ws

    ws.onopen = () => {
      console.log('[WS] Connected to SmartPark stream')
      clearTimeout(reconnectRef.current)
    }

    ws.onmessage = (evt) => {
      try {
        const data = JSON.parse(evt.data)
        if (data.type === 'state_update' && data.lots) {
          onUpdate(data.lots, data.timestamp)
        }
      } catch (e) {
        console.warn('[WS] Parse error', e)
      }
    }

    ws.onclose = () => {
      console.log('[WS] Disconnected — reconnecting in 3s...')
      reconnectRef.current = setTimeout(connect, 3000)
    }

    ws.onerror = (e) => console.warn('[WS] Error', e)
  }, [onUpdate])

  useEffect(() => {
    connect()
    return () => {
      clearTimeout(reconnectRef.current)
      wsRef.current?.close()
    }
  }, [connect])

  const sendPing = () => wsRef.current?.readyState === WebSocket.OPEN &&
    wsRef.current.send('ping')

  return { sendPing }
}

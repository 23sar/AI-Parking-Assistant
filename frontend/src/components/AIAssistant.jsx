/**
 * AIAssistant — right sidebar chat panel.
 * Sends messages to /api/assistant; receives LLM replies backed by real tool data.
 */
import React, { useState, useRef, useEffect } from 'react'
import { chatWithAssistant } from '../services/api'

const QUICK_PROMPTS = [
  "Which lot is cheapest right now?",
  "Find me parking near the city centre",
  "Why is BHMBCCMKT01 expensive?",
  "Compare the top 3 cheapest lots",
]

function TypingDots() {
  return (
    <div className="message thinking">
      <span style={{ letterSpacing: 3 }}>···</span> Thinking
    </div>
  )
}

export default function AIAssistant({ selectedLot, userLocation }) {
  const [messages,  setMessages]  = useState([
    {
      role: 'assistant',
      content: "Hi! I'm SmartPark — your AI parking assistant. Ask me anything about prices, availability, or where to park. I'll fetch real-time data to answer.",
    }
  ])
  const [input,     setInput]     = useState('')
  const [thinking,  setThinking]  = useState(false)
  const [provider,  setProvider]  = useState('')
  const bottomRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, thinking])

  const send = async (text) => {
    const userText = text || input.trim()
    if (!userText || thinking) return
    setInput('')

    const history = [...messages, { role: 'user', content: userText }]
    setMessages(history)
    setThinking(true)

    try {
      const response = await chatWithAssistant(
        history,
        userLocation?.lat,
        userLocation?.lon,
      )
      setProvider(response.provider + '/' + response.model)
      setMessages([...history, { role: 'assistant', content: response.reply }])
    } catch (err) {
      setMessages([
        ...history,
        { role: 'assistant', content: `⚠️ ${err.message}. Check that the backend is running and LLM_API_KEY is set.` }
      ])
    } finally {
      setThinking(false)
    }
  }

  const handleKey = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      send()
    }
  }

  return (
    <>
      {/* Header */}
      <div style={{
        padding: '14px 16px',
        borderBottom: '1px solid var(--border)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        flexShrink: 0,
      }}>
        <div>
          <div style={{ fontWeight: 700, fontSize: 14 }}>AI Assistant</div>
          {provider && (
            <div style={{ fontSize: 10, color: 'var(--text-muted)', fontFamily: 'var(--font-mono)', marginTop: 2 }}>
              {provider}
            </div>
          )}
        </div>
        <div className="live-badge">
          <div className="live-dot" />
          Tool-calling
        </div>
      </div>

      {/* Quick prompts */}
      {messages.length <= 1 && (
        <div style={{ padding: '10px 12px', borderBottom: '1px solid var(--border)', flexShrink: 0 }}>
          <div className="text-xs text-muted" style={{ marginBottom: 8, padding: '0 4px' }}>
            QUICK PROMPTS
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
            {QUICK_PROMPTS.map(p => (
              <button
                key={p}
                className="btn btn-ghost"
                style={{ justifyContent: 'flex-start', fontSize: 12, padding: '7px 10px' }}
                onClick={() => send(p)}
              >
                {p}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Messages */}
      <div className="chat-messages">
        {messages.map((m, i) => (
          <div key={i} className={`message ${m.role}`}>
            {m.content}
          </div>
        ))}
        {thinking && <TypingDots />}
        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div className="chat-input-row">
        <textarea
          className="chat-input"
          rows={2}
          placeholder="Ask about prices, availability, or directions…"
          value={input}
          onChange={e => setInput(e.target.value)}
          onKeyDown={handleKey}
          disabled={thinking}
        />
        <button
          className="btn btn-primary"
          onClick={() => send()}
          disabled={thinking || !input.trim()}
          style={{ alignSelf: 'flex-end', padding: '9px 14px' }}
        >
          {thinking ? '…' : '→'}
        </button>
      </div>
    </>
  )
}

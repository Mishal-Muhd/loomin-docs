import React, { useState, useRef, useEffect } from 'react'
import { useStore } from '../store'
import { sendChat } from '../utils/api'
import { Send, Sparkles, Wand2, ChevronDown, Bot, User, ExternalLink } from 'lucide-react'

interface Message {
  role: 'user' | 'assistant'
  content: string
  citations?: any[]
  meta?: {
    retrieval_time_ms: number
    token_generation_speed: number
    model: string
    pii_detections?: any[]
  }
}

interface Props {
  onInjectText: (text: string) => void
}

export default function AISidebar({ onInjectText }: Props) {
  const {
    user, currentDoc, selectedText,
    selectedModel, setSelectedModel,
    availableModels, setContextWindowPct,
  } = useStore()

  const [messages, setMessages] = useState<Message[]>([])
  const [input,    setInput]    = useState('')
  const [loading,  setLoading]  = useState(false)
  const bottomRef               = useRef<HTMLDivElement>(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  async function send(prompt: string, action?: 'summarize' | 'improve') {
    if (!user || !prompt.trim() || loading) return
    setLoading(true)

    const display = action ? `[${action.toUpperCase()}] ${prompt.slice(0, 80)}…` : prompt
    setMessages(m => [...m, { role: 'user', content: display }])
    setInput('')

    let fullPrompt = prompt
    if (action === 'summarize')
      fullPrompt = `Summarize the following text concisely:\n\n${prompt}`
    if (action === 'improve')
      fullPrompt = `Improve the following text for clarity, grammar, and style. Return only the improved text:\n\n${prompt}`

    try {
      const res = await sendChat({
        user_id:     user.id,
        doc_id:      currentDoc?.id,
        message:     fullPrompt,
        model:       selectedModel,
        doc_content: currentDoc?.content,
      })

      setContextWindowPct(res.context_window_pct ?? 0)

      const aiMsg: Message = {
        role:      'assistant',
        content:   res.response,
        citations: res.citations,
        meta: {
          retrieval_time_ms:      res.retrieval_time_ms,
          token_generation_speed: res.token_generation_speed,
          model:                  res.model,
          pii_detections:         res.pii_detections,
        },
      }
      setMessages(m => [...m, aiMsg])

      // Auto-inject for summarize/improve
      if (action) onInjectText(res.response)
    } catch (e: any) {
      const msg = e?.response?.data?.detail || 'Failed to reach AI. Is Ollama running?'
      setMessages(m => [...m, { role: 'assistant', content: `⚠ ${msg}` }])
    }
    setLoading(false)
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      send(input)
    }
  }

  return (
    <aside style={{
      width: 340,
      borderLeft: '1px solid var(--border2)',
      background: 'var(--sidebar)',
      display: 'flex',
      flexDirection: 'column',
      flexShrink: 0,
      overflow: 'hidden',
    }}>
      {/* ── Header ── */}
      <div style={{ padding: '12px 16px', borderBottom: '1px solid var(--border2)', flexShrink: 0 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 10 }}>
          <div style={{ background: 'var(--accent)', borderRadius: 8, padding: 5, display: 'flex' }}>
            <Sparkles size={14} color="#fff" />
          </div>
          <span style={{ font: '600 14px var(--font)', color: 'var(--text)' }}>AI Assistant</span>
        </div>

        {/* Model selector */}
        <div style={{ position: 'relative' }}>
          <select
            value={selectedModel}
            onChange={e => setSelectedModel(e.target.value)}
            style={{
              width: '100%', padding: '6px 28px 6px 10px',
              border: '1px solid var(--border)', borderRadius: 6,
              font: '400 12px var(--font)', color: 'var(--text)',
              background: 'var(--surface)', cursor: 'pointer', outline: 'none',
              appearance: 'none',
            }}
          >
            {availableModels.map(m => <option key={m} value={m}>{m}</option>)}
          </select>
          <ChevronDown size={12} style={{
            position: 'absolute', right: 8, top: '50%',
            transform: 'translateY(-50%)', pointerEvents: 'none', color: 'var(--text2)',
          }} />
        </div>

        {/* Quick actions when text is selected */}
        {selectedText && (
          <div style={{ marginTop: 10, padding: 10, background: 'var(--accent-bg)', borderRadius: 8 }}>
            <p style={{ font: '500 11px var(--font)', color: 'var(--accent)', marginBottom: 8 }}>
              Selected: &ldquo;{selectedText.slice(0, 60)}{selectedText.length > 60 ? '…' : ''}&rdquo;
            </p>
            <div style={{ display: 'flex', gap: 6 }}>
              <button
                className="btn btn-primary"
                style={{ flex: 1, fontSize: 11, padding: '5px 8px', justifyContent: 'center' }}
                onClick={() => send(selectedText, 'summarize')}
                disabled={loading}>
                Summarize
              </button>
              <button
                className="btn btn-primary"
                style={{ flex: 1, fontSize: 11, padding: '5px 8px', justifyContent: 'center', background: 'var(--success)' }}
                onClick={() => send(selectedText, 'improve')}
                disabled={loading}>
                <Wand2 size={11} /> Improve
              </button>
            </div>
          </div>
        )}
      </div>

      {/* ── Messages ── */}
      <div style={{
        flex: 1, overflow: 'auto', padding: '12px 14px',
        display: 'flex', flexDirection: 'column', gap: 12,
      }}>
        {messages.length === 0 && (
          <div style={{ textAlign: 'center', color: 'var(--text3)', padding: '40px 0' }}>
            <Bot size={28} style={{ marginBottom: 8, opacity: .4 }} />
            <p style={{ fontSize: 12 }}>
              Ask me anything about your documents.<br />
              Or select text and use Summarize / Improve.
            </p>
          </div>
        )}

        {messages.map((msg, i) => (
          <div key={i} className="animate-in" style={{ display: 'flex', gap: 8, alignItems: 'flex-start' }}>
            <div style={{
              width: 26, height: 26, borderRadius: '50%', flexShrink: 0,
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              background: msg.role === 'user' ? 'var(--surface2)' : 'var(--accent)',
            }}>
              {msg.role === 'user'
                ? <User size={13} color="var(--text2)" />
                : <Bot  size={13} color="#fff" />}
            </div>

            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={{
                background: msg.role === 'user' ? 'var(--surface2)' : 'var(--accent-bg)',
                borderRadius: 10, padding: '8px 12px',
                font: '400 13px var(--font)', color: 'var(--text)',
                lineHeight: 1.6, whiteSpace: 'pre-wrap', wordBreak: 'break-word',
              }}>
                {msg.content}
              </div>

              {/* Citations */}
              {msg.citations && msg.citations.length > 0 && (
                <div style={{ marginTop: 6, display: 'flex', flexDirection: 'column', gap: 4 }}>
                  {msg.citations.map((c: any) => (
                    <div key={c.index} style={{
                      background: 'var(--surface)', border: '1px solid var(--border2)',
                      borderRadius: 6, padding: '5px 8px', fontSize: 11, color: 'var(--text2)',
                    }}>
                      <span style={{ font: '600 11px var(--font)', color: 'var(--accent)' }}>[{c.index}]</span>
                      {' '}<strong>{c.source}</strong> — {c.chunk}
                    </div>
                  ))}
                </div>
              )}

              {/* Metadata */}
              {msg.meta && (
                <div style={{ marginTop: 4, fontSize: 10, color: 'var(--text3)', display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                  <span>⚡ {msg.meta.retrieval_time_ms}ms retrieval</span>
                  <span>🔤 {msg.meta.token_generation_speed} tok/s</span>
                  <span>🤖 {msg.meta.model}</span>
                  {msg.meta.pii_detections && msg.meta.pii_detections.length > 0 && (
                    <span style={{ color: 'var(--warn)' }}>🔒 {msg.meta.pii_detections.length} PII masked</span>
                  )}
                </div>
              )}

              {/* Insert into doc button */}
              {msg.role === 'assistant' && (
                <button
                  onClick={() => onInjectText(msg.content)}
                  style={{
                    marginTop: 4, border: 'none', background: 'none',
                    font: '500 11px var(--font)', color: 'var(--accent)',
                    cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 4, padding: '2px 0',
                  }}>
                  <ExternalLink size={10} /> Insert into document
                </button>
              )}
            </div>
          </div>
        ))}

        {/* Loading dots */}
        {loading && (
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: 'var(--text3)', fontSize: 12 }}>
            <style>{`
              @keyframes pulse { 0%,100%{opacity:.3;transform:scale(.8)} 50%{opacity:1;transform:scale(1)} }
            `}</style>
            <div style={{ display: 'flex', gap: 3 }}>
              {[0, 1, 2].map(i => (
                <div key={i} style={{
                  width: 6, height: 6, borderRadius: '50%', background: 'var(--accent)',
                  animation: `pulse 1s ${i * 0.2}s ease-in-out infinite`,
                }} />
              ))}
            </div>
            Thinking…
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {/* ── Input ── */}
      <div style={{ padding: '10px 14px', borderTop: '1px solid var(--border2)', flexShrink: 0 }}>
        <div style={{ display: 'flex', gap: 8, alignItems: 'flex-end' }}>
          <textarea
            value={input}
            onChange={e => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask about your documents… (Enter to send)"
            rows={2}
            style={{
              flex: 1, resize: 'none',
              border: '1px solid var(--border)', borderRadius: 8,
              padding: '8px 10px', font: '400 13px var(--font)',
              color: 'var(--text)', background: 'var(--surface)',
              outline: 'none', lineHeight: 1.5,
            }}
          />
          <button
            className="btn btn-primary btn-icon"
            onClick={() => send(input)}
            disabled={loading || !input.trim()}
            style={{ padding: 9, flexShrink: 0 }}>
            <Send size={15} />
          </button>
        </div>
      </div>
    </aside>
  )
}

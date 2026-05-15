import React from 'react'
import { useStore } from '../store'

export default function TokenBar() {
  const { contextWindowPct } = useStore()
  const pct = Math.min(contextWindowPct, 100)
  const color = pct < 60 ? 'var(--success)' : pct < 85 ? 'var(--warn)' : 'var(--danger)'

  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }} data-tip="Context window usage">
      <span style={{ fontSize: 11, color: 'var(--text3)', whiteSpace: 'nowrap' }}>Context</span>
      <div style={{ width: 80, height: 6, background: 'var(--border2)', borderRadius: 3, overflow: 'hidden' }}>
        <div style={{
          height: '100%', width: `${pct}%`, background: color,
          borderRadius: 3, transition: 'width 0.5s ease, background 0.3s',
        }} />
      </div>
      <span style={{ fontSize: 11, color, fontWeight: 500, minWidth: 34 }}>{pct.toFixed(0)}%</span>
    </div>
  )
}

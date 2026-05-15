import React, { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useStore } from '../store'
import { createUser, getUserByUsername } from '../utils/api'
import { FileText } from 'lucide-react'

export default function LoginPage() {
  const [username, setUsername] = useState('')
  const [loading,  setLoading]  = useState(false)
  const [error,    setError]    = useState('')
  const { setUser } = useStore()
  const navigate    = useNavigate()

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!username.trim()) return
    setLoading(true); setError('')
    try {
      let user: any
      try {
        user = await getUserByUsername(username.trim())
      } catch {
        user = await createUser(username.trim())
      }
      setUser(user)
      localStorage.setItem('loomin_user', JSON.stringify(user))
      navigate('/')
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Something went wrong.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div style={{
      minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center',
      background: 'linear-gradient(135deg, #f8f9fa 0%, #e8f0fe 100%)',
    }}>
      <div className="card" style={{ width: 380, padding: 40, textAlign: 'center' }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 10, marginBottom: 8 }}>
          <div style={{ background: 'var(--accent)', borderRadius: 10, padding: 8, display: 'flex' }}>
            <FileText size={22} color="#fff" />
          </div>
          <span style={{ font: '600 22px var(--font-serif)', color: 'var(--text)' }}>Loomin-Docs</span>
        </div>
        <p style={{ color: 'var(--text2)', marginBottom: 32, fontSize: 13 }}>
          Your private AI document workspace
        </p>

        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <input
            className="input"
            placeholder="Enter username"
            value={username}
            onChange={e => setUsername(e.target.value)}
            autoFocus
          />
          {error && <p style={{ color: 'var(--danger)', fontSize: 12 }}>{error}</p>}
          <button className="btn btn-primary" type="submit" disabled={loading} style={{ width: '100%', justifyContent: 'center', padding: '10px' }}>
            {loading ? 'Signing in…' : 'Sign in / Create account'}
          </button>
        </form>

        <p style={{ color: 'var(--text3)', fontSize: 11, marginTop: 20 }}>
          Your documents are private and stored locally.
        </p>
      </div>
    </div>
  )
}

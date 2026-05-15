import React, { useEffect } from 'react'
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { useStore } from './store'
import LoginPage  from './pages/LoginPage'
import DocsGrid   from './pages/DocsGrid'
import EditorPage from './pages/EditorPage'
import './index.css'

export default function App() {
  const { user, setUser, setAvailableModels } = useStore()

  // Restore user from localStorage on first load
  useEffect(() => {
    const saved = localStorage.getItem('loomin_user')
    if (saved) {
      try { setUser(JSON.parse(saved)) } catch { localStorage.removeItem('loomin_user') }
    }
  }, [])

  // Fetch available Ollama models once user is known
  useEffect(() => {
    if (!user) return
    import('./utils/api').then(({ getModels }) =>
      getModels()
        .then(data => {
          const names: string[] = (data.models || []).map((m: any) => m.name || m)
          if (names.length) setAvailableModels(names)
        })
        .catch(() => {/* Ollama may not be ready yet – use defaults */})
    )
  }, [user])

  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={user ? <Navigate to="/" replace /> : <LoginPage />} />
        <Route path="/"      element={user ? <DocsGrid />   : <Navigate to="/login" replace />} />
        <Route path="/doc/:docId" element={user ? <EditorPage /> : <Navigate to="/login" replace />} />
        <Route path="*"      element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  )
}

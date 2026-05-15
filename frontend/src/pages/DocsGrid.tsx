import React, { useEffect, useState, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { useStore } from '../store'
import { listDocuments, createDocument, deleteDocument, listFiles, uploadFile, deleteFile } from '../utils/api'
import { FileText, Plus, Trash2, Upload, File, LogOut, FolderOpen, RefreshCw } from 'lucide-react'
import { formatDistanceToNow } from 'date-fns'

type Tab = 'docs' | 'files'

export default function DocsGrid() {
  const { user, setUser }       = useStore()
  const navigate                = useNavigate()
  const [tab, setTab]           = useState<Tab>('docs')
  const [docs, setDocs]         = useState<any[]>([])
  const [files, setFiles]       = useState<any[]>([])
  const [loading, setLoading]   = useState(true)
  const [newTitle, setNewTitle] = useState('')
  const [creating, setCreating] = useState(false)
  const [uploading, setUploading] = useState(false)
  const fileInputRef            = useRef<HTMLInputElement>(null)

  useEffect(() => { loadDocs(); loadFiles() }, [])

  async function loadDocs() {
    setLoading(true)
    try { setDocs(await listDocuments(user!.id)) } catch {}
    setLoading(false)
  }

  async function loadFiles() {
    try { setFiles(await listFiles(user!.id)) } catch {}
  }

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault()
    if (!newTitle.trim()) return
    setCreating(true)
    try {
      const doc = await createDocument(user!.id, newTitle.trim())
      navigate(`/doc/${doc.id}`)
    } catch {}
    setCreating(false)
  }

  async function handleDelete(docId: string, e: React.MouseEvent) {
    e.stopPropagation()
    if (!confirm('Delete this document?')) return
    await deleteDocument(docId, user!.id)
    setDocs(d => d.filter(x => x.id !== docId))
  }

  async function handleUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0]
    if (!file || !user) return
    setUploading(true)
    try {
      await uploadFile(user.id, file)
      await loadFiles()
    } catch (err: any) {
      alert(err?.response?.data?.detail || 'Upload failed')
    }
    setUploading(false)
    e.target.value = ''
  }

  async function handleDeleteFile(fileId: string) {
    if (!confirm('Remove this file from RAG context?')) return
    await deleteFile(user!.id, fileId)
    setFiles(f => f.filter(x => x.id !== fileId))
  }

  function handleLogout() {
    setUser(null)
    localStorage.removeItem('loomin_user')
    navigate('/login')
  }

  return (
    <div style={{ minHeight: '100vh', background: 'var(--bg)' }}>
      {/* Top bar */}
      <header style={{
        background: 'var(--surface)', borderBottom: '1px solid var(--border2)',
        padding: '0 24px', height: 56, display: 'flex', alignItems: 'center',
        gap: 12, boxShadow: '0 1px 3px rgba(0,0,0,.08)',
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, flex: 1 }}>
          <div style={{ background: 'var(--accent)', borderRadius: 8, padding: 6, display: 'flex' }}>
            <FileText size={18} color="#fff" />
          </div>
          <span style={{ font: '600 16px var(--font-serif)', color: 'var(--text)' }}>Loomin-Docs</span>
        </div>
        <span style={{ fontSize: 13, color: 'var(--text2)' }}>{user?.username}</span>
        <button className="btn btn-ghost btn-icon" onClick={handleLogout} data-tip="Sign out">
          <LogOut size={16} />
        </button>
      </header>

      <main style={{ maxWidth: 1100, margin: '0 auto', padding: '32px 24px' }}>
        {/* Tabs */}
        <div style={{ display: 'flex', gap: 4, marginBottom: 28, borderBottom: '1px solid var(--border2)', paddingBottom: 0 }}>
          {(['docs', 'files'] as Tab[]).map(t => (
            <button key={t} onClick={() => setTab(t)} style={{
              padding: '8px 16px', background: 'none', border: 'none', cursor: 'pointer',
              font: `500 14px var(--font)`, color: tab === t ? 'var(--accent)' : 'var(--text2)',
              borderBottom: tab === t ? '2px solid var(--accent)' : '2px solid transparent',
              marginBottom: -1, transition: 'all var(--transition)',
            }}>
              {t === 'docs' ? <><FolderOpen size={14} style={{ marginRight: 6, verticalAlign: 'middle' }} />Documents</> : <><File size={14} style={{ marginRight: 6, verticalAlign: 'middle' }} />RAG Files</>}
            </button>
          ))}
        </div>

        {tab === 'docs' && (
          <>
            {/* New doc form */}
            <form onSubmit={handleCreate} style={{ display: 'flex', gap: 10, marginBottom: 28 }}>
              <input className="input" style={{ maxWidth: 340 }}
                placeholder="New document title…"
                value={newTitle} onChange={e => setNewTitle(e.target.value)} />
              <button className="btn btn-primary" type="submit" disabled={creating || !newTitle.trim()}>
                <Plus size={15} /> New
              </button>
              <button className="btn btn-ghost btn-icon" type="button" onClick={loadDocs} data-tip="Refresh">
                <RefreshCw size={15} />
              </button>
            </form>

            {/* Grid */}
            {loading ? (
              <div style={{ textAlign: 'center', color: 'var(--text3)', padding: 60 }}>Loading…</div>
            ) : docs.length === 0 ? (
              <div style={{ textAlign: 'center', color: 'var(--text3)', padding: 60 }}>
                <FileText size={40} style={{ marginBottom: 12, opacity: .3 }} />
                <p>No documents yet. Create your first one above.</p>
              </div>
            ) : (
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))', gap: 16 }}>
                {docs.map(doc => (
                  <div key={doc.id} className="card animate-in" style={{
                    padding: '18px 16px', cursor: 'pointer', position: 'relative',
                    transition: 'box-shadow var(--transition), transform var(--transition)',
                  }}
                    onClick={() => navigate(`/doc/${doc.id}`)}
                    onMouseEnter={e => { (e.currentTarget as HTMLElement).style.boxShadow = 'var(--shadow)'; (e.currentTarget as HTMLElement).style.transform = 'translateY(-2px)' }}
                    onMouseLeave={e => { (e.currentTarget as HTMLElement).style.boxShadow = ''; (e.currentTarget as HTMLElement).style.transform = '' }}
                  >
                    {/* Thumbnail */}
                    <div style={{
                      height: 100, background: 'var(--surface2)', borderRadius: 6,
                      marginBottom: 12, display: 'flex', alignItems: 'center', justifyContent: 'center',
                      border: '1px solid var(--border2)',
                    }}>
                      <FileText size={32} color="var(--text3)" />
                    </div>
                    <p style={{ font: '500 13px var(--font)', color: 'var(--text)', marginBottom: 4,
                      whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                      {doc.title}
                    </p>
                    <p style={{ font: '400 11px var(--font)', color: 'var(--text3)' }}>
                      v{doc.version} · {formatDistanceToNow(new Date(doc.updated_at), { addSuffix: true })}
                    </p>
                    <button className="btn btn-danger btn-icon" style={{
                      position: 'absolute', top: 8, right: 8, opacity: 0, transition: 'opacity var(--transition)',
                      padding: 4,
                    }}
                      onClick={e => handleDelete(doc.id, e)}
                      onMouseEnter={e => (e.currentTarget as HTMLElement).style.opacity = '1'}
                    >
                      <Trash2 size={13} />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </>
        )}

        {tab === 'files' && (
          <>
            <div style={{ display: 'flex', gap: 10, marginBottom: 28 }}>
              <input ref={fileInputRef} type="file" accept=".pdf,.md,.txt" style={{ display: 'none' }} onChange={handleUpload} />
              <button className="btn btn-primary" onClick={() => fileInputRef.current?.click()} disabled={uploading}>
                <Upload size={15} /> {uploading ? 'Uploading…' : 'Upload File'}
              </button>
              <span style={{ fontSize: 12, color: 'var(--text3)', alignSelf: 'center' }}>
                PDF, Markdown, and TXT files are indexed for AI context
              </span>
            </div>

            {files.length === 0 ? (
              <div style={{ textAlign: 'center', color: 'var(--text3)', padding: 60 }}>
                <File size={40} style={{ marginBottom: 12, opacity: .3 }} />
                <p>No files uploaded yet. Upload PDF, MD, or TXT files to use as AI context.</p>
              </div>
            ) : (
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(220px, 1fr))', gap: 14 }}>
                {files.map(f => (
                  <div key={f.id} className="card animate-in" style={{ padding: '14px 16px', display: 'flex', flexDirection: 'column', gap: 8 }}>
                    <div style={{ display: 'flex', alignItems: 'flex-start', gap: 10 }}>
                      <File size={20} color="var(--accent)" style={{ flexShrink: 0, marginTop: 2 }} />
                      <div style={{ flex: 1, minWidth: 0 }}>
                        <p style={{ font: '500 13px var(--font)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                          {f.filename}
                        </p>
                        <p style={{ font: '400 11px var(--font)', color: 'var(--text3)' }}>
                          {(f.file_size / 1024).toFixed(1)} KB
                        </p>
                      </div>
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                      <span className={`badge ${f.indexed ? 'badge-green' : ''}`} style={!f.indexed ? { background: 'var(--surface2)', color: 'var(--text3)' } : {}}>
                        {f.indexed ? '✓ Indexed' : 'Not indexed'}
                      </span>
                      <button className="btn btn-danger btn-icon" style={{ padding: 4 }} onClick={() => handleDeleteFile(f.id)}>
                        <Trash2 size={13} />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </>
        )}
      </main>
    </div>
  )
}

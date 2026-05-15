import React, { useEffect, useState, useRef } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { useEditor, EditorContent } from '@tiptap/react'
import StarterKit from '@tiptap/starter-kit'
import Underline from '@tiptap/extension-underline'
import TextStyle from '@tiptap/extension-text-style'
import { Color } from '@tiptap/extension-color'
import Highlight from '@tiptap/extension-highlight'
import Heading from '@tiptap/extension-heading'
import { useStore } from '../store'
import { getDocument, saveDocument } from '../utils/api'
import EditorToolbar from '../components/EditorToolbar'
import AISidebar     from '../components/AISidebar'
import TokenBar      from '../components/TokenBar'
import { ArrowLeft, Save, Loader2 } from 'lucide-react'

export default function EditorPage() {
  const { docId } = useParams<{ docId: string }>()
  const navigate  = useNavigate()
  const {
    user, setCurrentDoc,
    setSelectedText, setContextWindowPct,
  } = useStore()

  const [title,   setTitle]   = useState('')
  const [saving,  setSaving]  = useState(false)
  const [loading, setLoading] = useState(true)
  const [saved,   setSaved]   = useState(true)
  const autoSaveTimer         = useRef<ReturnType<typeof setTimeout>>()

  const editor = useEditor({
    extensions: [
      StarterKit.configure({ heading: false }),
      Heading.configure({ levels: [1, 2, 3] }),
      Underline,
      TextStyle,
      Color,
      Highlight.configure({ multicolor: true }),
    ],
    content: '',
    onSelectionUpdate({ editor }) {
      const { from, to } = editor.state.selection
      setSelectedText(from !== to ? editor.state.doc.textBetween(from, to, ' ') : '')
    },
    onUpdate({ editor }) {
      setSaved(false)
      // Debounced auto-save
      clearTimeout(autoSaveTimer.current)
      autoSaveTimer.current = setTimeout(
        () => doSave(editor.getHTML()), 2000
      )
      // Real-time token visualisation (approx 4 chars per token)
      const pct = Math.min((editor.getText().length / 4 / 8192) * 100, 100)
      setContextWindowPct(pct)
    },
  })

  // Load document once editor is ready
  useEffect(() => {
    if (!docId || !user || !editor) return
    setLoading(true)
    getDocument(docId, user.id)
      .then(doc => {
        setTitle(doc.title)
        setCurrentDoc(doc)
        editor.commands.setContent(doc.content || '<p></p>')
        setLoading(false)
      })
      .catch(() => navigate('/'))
  }, [docId, user, editor])

  async function doSave(content?: string) {
    if (!docId || !user || !title) return
    setSaving(true)
    try {
      await saveDocument(docId, user.id, title, content ?? editor?.getHTML() ?? '')
      setSaved(true)
    } catch (e) {
      console.error('Save failed', e)
    }
    setSaving(false)
  }

  /** Insert AI-generated text at cursor or replace current selection */
  function injectText(text: string) {
    if (!editor) return
    const { from, to } = editor.state.selection
    if (from !== to) {
      editor.chain().focus().deleteSelection().insertContent(text).run()
    } else {
      editor.chain().focus().insertContent(text).run()
    }
  }

  if (loading) return (
    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100vh' }}>
      <Loader2 size={28} className="spinner" color="var(--accent)" />
    </div>
  )

  return (
    <div style={{
      display: 'flex', flexDirection: 'column',
      height: '100vh', background: 'var(--bg)', overflow: 'hidden',
    }}>

      {/* ── App bar ── */}
      <header style={{
        background: 'var(--surface)', borderBottom: '1px solid var(--border2)',
        padding: '0 16px', height: 52, display: 'flex', alignItems: 'center',
        gap: 12, boxShadow: 'var(--shadow-sm)', flexShrink: 0, zIndex: 10,
      }}>
        <button
          className="btn btn-ghost btn-icon"
          onClick={() => navigate('/')}
          title="Back to documents">
          <ArrowLeft size={18} />
        </button>

        <input
          value={title}
          onChange={e => { setTitle(e.target.value); setSaved(false) }}
          onBlur={() => doSave()}
          style={{
            border: 'none', outline: 'none',
            font: '500 16px var(--font)', color: 'var(--text)',
            background: 'transparent', flex: 1, minWidth: 0,
          }}
          placeholder="Document title"
        />

        <TokenBar />

        <button
          className="btn btn-primary"
          onClick={() => doSave()}
          disabled={saving || saved}
          style={{ flexShrink: 0 }}>
          {saving
            ? <><Loader2 size={14} className="spinner" /> Saving…</>
            : saved
              ? '✓ Saved'
              : <><Save size={14} /> Save</>}
        </button>
      </header>

      {/* ── Formatting toolbar ── */}
      <EditorToolbar editor={editor} />

      {/* ── Editor + Sidebar ── */}
      <div style={{ display: 'flex', flex: 1, overflow: 'hidden' }}>

        {/* Paper canvas */}
        <div style={{
          flex: 1, overflow: 'auto',
          display: 'flex', justifyContent: 'center',
          padding: '32px 24px', background: 'var(--bg)',
        }}>
          <div style={{
            width: '100%', maxWidth: 760,
            background: 'var(--editor-bg)',
            borderRadius: 12, boxShadow: 'var(--shadow)',
            padding: '48px 56px', minHeight: 600,
          }}>
            {editor && <EditorContent editor={editor} />}
          </div>
        </div>

        {/* AI Sidebar */}
        <AISidebar onInjectText={injectText} />
      </div>
    </div>
  )
}

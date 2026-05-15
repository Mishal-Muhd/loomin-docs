import React from 'react'
import type { Editor } from '@tiptap/core'
import {
  Bold, Italic, Underline, Code, Strikethrough,
  Heading1, Heading2, Heading3,
  List, ListOrdered, Quote, Minus,
} from 'lucide-react'

interface Props { editor: Editor | null }

const HEADER_COLORS = [
  { color: '#1a73e8', label: 'Blue'   },
  { color: '#d93025', label: 'Red'    },
  { color: '#1e8e3e', label: 'Green'  },
  { color: '#f29900', label: 'Orange' },
  { color: '#8430ce', label: 'Purple' },
]

export default function EditorToolbar({ editor }: Props) {
  if (!editor) return null

  const btnStyle = (active: boolean): React.CSSProperties => ({
    padding: '5px 7px',
    border: 'none',
    cursor: 'pointer',
    borderRadius: 6,
    background: active ? 'var(--accent-bg)' : 'transparent',
    color: active ? 'var(--accent)' : 'var(--text2)',
    display: 'inline-flex',
    alignItems: 'center',
    transition: 'all var(--transition)',
  })

  const Divider = () => (
    <div style={{ width: 1, height: 20, background: 'var(--border2)', margin: '0 4px' }} />
  )

  return (
    <div style={{
      background: 'var(--toolbar)',
      borderBottom: '1px solid var(--border2)',
      padding: '6px 16px',
      display: 'flex',
      alignItems: 'center',
      gap: 2,
      flexWrap: 'wrap',
      flexShrink: 0,
    }}>
      {/* Headings */}
      <button style={btnStyle(editor.isActive('heading', { level: 1 }))}
        onClick={() => editor.chain().focus().toggleHeading({ level: 1 }).run()}>
        <Heading1 size={16} />
      </button>
      <button style={btnStyle(editor.isActive('heading', { level: 2 }))}
        onClick={() => editor.chain().focus().toggleHeading({ level: 2 }).run()}>
        <Heading2 size={16} />
      </button>
      <button style={btnStyle(editor.isActive('heading', { level: 3 }))}
        onClick={() => editor.chain().focus().toggleHeading({ level: 3 }).run()}>
        <Heading3 size={16} />
      </button>

      <Divider />

      {/* Text formatting */}
      <button style={btnStyle(editor.isActive('bold'))}
        onClick={() => editor.chain().focus().toggleBold().run()}>
        <Bold size={15} />
      </button>
      <button style={btnStyle(editor.isActive('italic'))}
        onClick={() => editor.chain().focus().toggleItalic().run()}>
        <Italic size={15} />
      </button>
      <button style={btnStyle(editor.isActive('underline'))}
        onClick={() => editor.chain().focus().toggleUnderline().run()}>
        <Underline size={15} />
      </button>
      <button style={btnStyle(editor.isActive('strike'))}
        onClick={() => editor.chain().focus().toggleStrike().run()}>
        <Strikethrough size={15} />
      </button>
      <button style={btnStyle(editor.isActive('code'))}
        onClick={() => editor.chain().focus().toggleCode().run()}>
        <Code size={15} />
      </button>

      <Divider />

      {/* Lists */}
      <button style={btnStyle(editor.isActive('bulletList'))}
        onClick={() => editor.chain().focus().toggleBulletList().run()}>
        <List size={15} />
      </button>
      <button style={btnStyle(editor.isActive('orderedList'))}
        onClick={() => editor.chain().focus().toggleOrderedList().run()}>
        <ListOrdered size={15} />
      </button>
      <button style={btnStyle(editor.isActive('blockquote'))}
        onClick={() => editor.chain().focus().toggleBlockquote().run()}>
        <Quote size={15} />
      </button>
      <button style={btnStyle(false)}
        onClick={() => editor.chain().focus().setHorizontalRule().run()}>
        <Minus size={15} />
      </button>

      <Divider />

      {/* Header color swatches */}
      <span style={{ fontSize: 11, color: 'var(--text3)', marginRight: 4 }}>Header color:</span>
      {HEADER_COLORS.map(({ color, label }) => (
        <button
          key={color}
          title={label}
          onClick={() => editor.chain().focus().setColor(color).run()}
          style={{
            width: 18,
            height: 18,
            borderRadius: '50%',
            background: color,
            border: editor.isActive('textStyle', { color }) ? '2px solid var(--text)' : '2px solid transparent',
            cursor: 'pointer',
            padding: 0,
            outline: 'none',
          }}
        />
      ))}
      <button
        onClick={() => editor.chain().focus().unsetColor().run()}
        style={{ ...btnStyle(false), fontSize: 11, padding: '3px 6px' }}>
        Clear
      </button>
    </div>
  )
}

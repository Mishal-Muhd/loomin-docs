import { create } from 'zustand'

interface User {
  id: string
  username: string
  folder_path: string
}

interface Document {
  id: string
  title: string
  content: string
  version: number
  updated_at: string
}

interface AppState {
  user: User | null
  setUser: (u: User | null) => void

  currentDoc: Document | null
  setCurrentDoc: (d: Document | null) => void

  selectedModel: string
  setSelectedModel: (m: string) => void

  availableModels: string[]
  setAvailableModels: (ms: string[]) => void

  contextWindowPct: number
  setContextWindowPct: (n: number) => void

  selectedText: string
  setSelectedText: (t: string) => void
}

export const useStore = create<AppState>((set) => ({
  user:                null,
  setUser:             (u) => set({ user: u }),

  currentDoc:          null,
  setCurrentDoc:       (d) => set({ currentDoc: d }),

  selectedModel:       'llama3',
  setSelectedModel:    (m) => set({ selectedModel: m }),

  availableModels:     ['llama3', 'mistral'],
  setAvailableModels:  (ms) => set({ availableModels: ms }),

  contextWindowPct:    0,
  setContextWindowPct: (n) => set({ contextWindowPct: n }),

  selectedText:        '',
  setSelectedText:     (t) => set({ selectedText: t }),
}))

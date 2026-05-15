import axios from 'axios'

const api = axios.create({ baseURL: '/api' })

// Users
export const createUser = (username: string) =>
  api.post('/users/', { username }).then(r => r.data)

export const getUserByUsername = (username: string) =>
  api.get(`/users/${username}`).then(r => r.data)

// Documents
export const listDocuments = (userId: string) =>
  api.get(`/documents/user/${userId}`).then(r => r.data)

export const getDocument = (docId: string, userId: string) =>
  api.get(`/documents/${docId}`, { params: { user_id: userId } }).then(r => r.data)

export const createDocument = (userId: string, title: string, content = '') =>
  api.post('/documents/', { user_id: userId, title, content }).then(r => r.data)

export const saveDocument = (docId: string, userId: string, title: string, content: string) =>
  api.put(`/documents/${docId}`, { title, content }, { params: { user_id: userId } }).then(r => r.data)

export const deleteDocument = (docId: string, userId: string) =>
  api.delete(`/documents/${docId}`, { params: { user_id: userId } }).then(r => r.data)

export const getVersions = (docId: string, userId: string) =>
  api.get(`/documents/${docId}/versions`, { params: { user_id: userId } }).then(r => r.data)

// Files
export const uploadFile = (userId: string, file: File) => {
  const fd = new FormData()
  fd.append('user_id', userId)
  fd.append('file', file)
  return api.post('/files/upload', fd).then(r => r.data)
}

export const listFiles = (userId: string) =>
  api.get(`/files/list/${userId}`).then(r => r.data)

export const deleteFile = (userId: string, fileId: string) =>
  api.delete(`/files/${userId}/${fileId}`).then(r => r.data)

// Chat
export const sendChat = (payload: {
  user_id: string
  doc_id?: string
  message: string
  model: string
  doc_content?: string
}) => api.post('/chat/', payload).then(r => r.data)

export const getChatHistory = (userId: string, docId?: string) =>
  api.get(`/chat/history/${userId}`, { params: docId ? { doc_id: docId } : {} }).then(r => r.data)

export const getModels = () =>
  api.get('/chat/models').then(r => r.data)

export const healthCheck = () =>
  api.get('/health/').then(r => r.data)

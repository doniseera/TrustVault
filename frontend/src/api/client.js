const DEFAULT_API_BASE = import.meta.env.PROD
  ? 'https://trustvault-backend-wabr.onrender.com'
  : 'http://127.0.0.1:8000'

export const API_BASE = (import.meta.env.VITE_API_BASE_URL || DEFAULT_API_BASE).replace(/\/$/, '')
const TOKEN_KEY = 'trustvault_token'

export class ApiError extends Error {
  constructor(message, status) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

export function getStoredToken() {
  return localStorage.getItem(TOKEN_KEY)
}

export function setStoredToken(token) {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token)
  } else {
    localStorage.removeItem(TOKEN_KEY)
  }
}

async function safeFetch(url, options) {
  try {
    return await fetch(url, options)
  } catch {
    throw new ApiError(
      'Unable to reach the TrustVault backend server. Please wait a moment and try again.',
      0
    )
  }
}

async function parseErrorMessage(response) {
  try {
    const data = await response.json()
    if (typeof data?.detail === 'string') {
      return data.detail
    }
    if (Array.isArray(data?.detail) && data.detail.length > 0) {
      return data.detail.map((item) => item.msg || String(item)).join('; ')
    }
    return `Request failed with status ${response.status}`
  } catch {
    return `Request failed with status ${response.status}`
  }
}

function notifyIfUnauthorized(path, status) {
  if (
    status === 401 &&
    !path.startsWith('/api/auth/login') &&
    !path.startsWith('/api/auth/register')
  ) {
    setStoredToken(null)
    window.dispatchEvent(new Event('trustvault:unauthorized'))
  }
}

export async function apiRequest(path, options = {}) {
  const token = getStoredToken()
  const headers = new Headers(options.headers || {})

  if (token) {
    headers.set('Authorization', `Bearer ${token}`)
  }

  const isFormData = options.body instanceof FormData
  if (!isFormData && options.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }

  const response = await safeFetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  })

  if (!response.ok) {
    notifyIfUnauthorized(path, response.status)
    const message = await parseErrorMessage(response)
    throw new ApiError(message, response.status)
  }

  if (response.status === 204) {
    return null
  }

  return response.json()
}

export const authApi = {
  register: (payload) =>
    apiRequest('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  login: (payload) =>
    apiRequest('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  me: () => apiRequest('/api/auth/me'),
}

export const documentsApi = {
  list: () => apiRequest('/api/documents'),
  upload: (formData) =>
    apiRequest('/api/documents', {
      method: 'POST',
      body: formData,
    }),
  detail: (id) => apiRequest(`/api/documents/${id}`),
  remove: (id) =>
    apiRequest(`/api/documents/${id}`, {
      method: 'DELETE',
    }),
  async preview(id) {
    const token = getStoredToken()
    const path = `/api/documents/${id}/preview`
    const response = await safeFetch(`${API_BASE}${path}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
    if (!response.ok) {
      notifyIfUnauthorized(path, response.status)
      throw new ApiError(await parseErrorMessage(response), response.status)
    }
    const contentType = response.headers.get('content-type') || ''
    if (contentType.includes('application/json')) {
      return { kind: 'json', data: await response.json() }
    }
    return {
      kind: 'blob',
      blob: await response.blob(),
      contentType,
    }
  },
  async download(id, fallbackFilename = 'document') {
    const token = getStoredToken()
    const path = `/api/documents/${id}/download`
    const response = await safeFetch(`${API_BASE}${path}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
    if (!response.ok) {
      notifyIfUnauthorized(path, response.status)
      throw new ApiError(await parseErrorMessage(response), response.status)
    }

    const disposition = response.headers.get('content-disposition') || ''
    const match = disposition.match(/filename\*?=(?:UTF-8'')?["']?([^"';]+)["']?/i)
    const filename = match ? decodeURIComponent(match[1]) : fallbackFilename

    const blob = await response.blob()
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = filename
    document.body.appendChild(link)
    link.click()
    link.remove()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  },
}

export const sharesApi = {
  list: (documentId) => apiRequest(`/api/documents/${documentId}/shares`),
  create: (documentId, payload) =>
    apiRequest(`/api/documents/${documentId}/shares`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  update: (documentId, shareId, payload) =>
    apiRequest(`/api/documents/${documentId}/shares/${shareId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  revoke: (documentId, shareId) =>
    apiRequest(`/api/documents/${documentId}/shares/${shareId}`, {
      method: 'DELETE',
    }),
}

export const auditApi = {
  listAll: ({ documentId, result } = {}) => {
    const params = new URLSearchParams()
    if (documentId) params.set('document_id', String(documentId))
    if (result) params.set('result', result)
    const qs = params.toString()
    return apiRequest(`/api/audit${qs ? `?${qs}` : ''}`)
  },
  listForDocument: (documentId) => apiRequest(`/api/documents/${documentId}/audit`),
}

// Hosted builds set VITE_API_URL to the backend's public URL; local dev and docker use the '/api' proxy.
export const DEFAULT_API_BASE_URL = (
  import.meta.env.VITE_API_URL || import.meta.env.VITE_API_BASE_URL || '/api'
).replace(/\/$/, '')

const STORAGE_KEY = 'skillforge_api_base_url'

export function isCapacitorNative() {
  return typeof window !== 'undefined' && Boolean(window.Capacitor?.isNativePlatform?.())
}

export function getEffectiveApiBaseUrl() {
  if (typeof window !== 'undefined') {
    try {
      const saved = window.localStorage.getItem(STORAGE_KEY)
      if (saved && saved.trim()) {
        return saved.trim().replace(/\/$/, '')
      }
    } catch {
      // Ignore storage errors
    }
  }
  if (isCapacitorNative() && DEFAULT_API_BASE_URL.startsWith('/')) {
    // Android emulator host loopback; users on physical devices can set LAN IP or http://127.0.0.1:8000 (Termux)
    return 'http://10.0.2.2:8000'
  }
  return DEFAULT_API_BASE_URL
}

export function setStoredApiBaseUrl(url) {
  if (typeof window === 'undefined') return
  try {
    const cleaned = String(url || '').trim().replace(/\/$/, '')
    if (cleaned) {
      window.localStorage.setItem(STORAGE_KEY, cleaned)
    } else {
      window.localStorage.removeItem(STORAGE_KEY)
    }
  } catch {
    // Ignore storage errors
  }
}

export class SkillForgeApiClient {
  constructor(baseUrl = null) {
    this._explicitBaseUrl = baseUrl ? baseUrl.replace(/\/$/, '') : null
  }

  get baseUrl() {
    return this._explicitBaseUrl || getEffectiveApiBaseUrl()
  }

  async checkHealth({ signal } = {}) {
    const response = await fetch(`${this.baseUrl}/health`, { method: 'GET', signal })
    if (!response.ok) {
      throw new Error(`Health check failed (HTTP ${response.status})`)
    }
    return response.json()
  }

  async fetchRoles({ signal } = {}) {
    const response = await fetch(`${this.baseUrl}/roles`, { method: 'GET', signal })
    if (!response.ok) {
      throw new Error(`Roles fetch failed (HTTP ${response.status})`)
    }
    return response.json()
  }

  async analyzeResume({
    resumeFile,
    jdFile,
    jdText,
    jdMode,
    inferPrerequisites = true,
    excludedPrerequisites = [],
  }) {
    const formData = new FormData()
    formData.append('file', resumeFile)
    formData.append('infer_prerequisites', String(Boolean(inferPrerequisites)))
    if (excludedPrerequisites.length > 0) {
      formData.append('excluded_prerequisites', JSON.stringify(excludedPrerequisites))
    }
    if (jdMode === 'file' && jdFile) {
      formData.append('job_description', jdFile)
    } else if (jdMode === 'text' && jdText && jdText.trim()) {
      formData.append('job_description_text', jdText.trim())
    }

    const response = await fetch(`${this.baseUrl}/analyze`, {
      method: 'POST',
      body: formData,
    })

    if (!response.ok) {
      const errorPayload = await response.json().catch(() => ({}))
      throw new Error(errorPayload.detail || 'Pipeline failed')
    }
    return response.json()
  }

  async analyzeProfile(profilePayload) {
    const goal = String(profilePayload.careerGoal || '').trim()
    const targetRole = !goal || goal.toLowerCase().startsWith('not sure') ? 'Not sure' : goal
    const response = await fetch(`${this.baseUrl}/analyze-profile`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        education: profilePayload.education,
        interests: profilePayload.interests,
        currentSkills: profilePayload.currentSkills,
        targetRole,
        experienceLevel: String(profilePayload.experienceLevel || 'beginner').toLowerCase(),
        hoursPerWeek: Number(profilePayload.hoursPerWeek || 10),
        targetWeeks: Number(profilePayload.targetWeeks || 12),
        inferPrerequisites: Boolean(profilePayload.inferPrerequisites ?? true),
      }),
    })

    if (!response.ok) {
      const errorPayload = await response.json().catch(() => ({}))
      throw new Error(errorPayload.detail || `Profile analysis failed (${response.status})`)
    }
    return response.json()
  }

  async reoptimizeRoadmap(payload, { signal } = {}) {
    const response = await fetch(`${this.baseUrl}/reoptimize`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      signal,
      body: JSON.stringify(payload),
    })

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`)
    }
    return response.json()
  }
}

export const apiClient = new SkillForgeApiClient()

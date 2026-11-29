import { useState } from 'react'
import BrandLogo from '../components/BrandLogo'
import LoadingState from '../components/LoadingState'
import ResultsDashboard from '../components/ResultsDashboard'
import UploadCard from '../components/UploadCard'
import { DEMO_SNAPSHOTS, DEMO_SNAPSHOT_MAP } from '../data/demoSnapshots'

// Hosted builds set VITE_API_URL to the backend's public URL; local dev and docker use the '/api' proxy.
const API_BASE_URL = (
  import.meta.env.VITE_API_URL || import.meta.env.VITE_API_BASE_URL || '/api'
).replace(/\/$/, '')

async function analyzeResume({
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

  const response = await fetch(`${API_BASE_URL}/analyze`, {
    method: 'POST',
    body: formData,
  })

  if (!response.ok) {
    const errorPayload = await response.json().catch(() => ({}))
    throw new Error(errorPayload.detail || 'Pipeline failed')
  }
  return response.json()
}

async function analyzeProfile(profilePayload) {
  const goal = String(profilePayload.careerGoal || '').trim()
  const targetRole = !goal || goal.toLowerCase().startsWith('not sure') ? 'Not sure' : goal
  const response = await fetch(`${API_BASE_URL}/analyze-profile`, {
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

function getAnalysisKey(data) {
  if (!data) return 'none'
  const raw =
    data.analysisId ||
    data.id ||
    [
      data.fileName || 'profile',
      data.overview?.bestFitRole || 'role',
      data.overview?.targetRole || 'none',
    ].join('::')
  return String(raw)
}

const VISIBLE_DEMO_SNAPSHOTS = DEMO_SNAPSHOTS.filter((snap) => snap.id !== 'student-explorer')

function getInitialDemoId() {
  if (typeof window === 'undefined') return null
  const param = new URLSearchParams(window.location.search).get('demo')
  if (param && DEMO_SNAPSHOT_MAP[param]) return param
  return null
}

function ResumeAnalyzerPage() {
  const initialDemoId = getInitialDemoId()
  const [isLoading, setIsLoading] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')
  const [fallbackDemoId, setFallbackDemoId] = useState(null)
  const [activeDemoId, setActiveDemoId] = useState(initialDemoId)
  const [result, setResult] = useState(() =>
    initialDemoId ? DEMO_SNAPSHOT_MAP[initialDemoId]?.data || null : null,
  )
  const [lastParams, setLastParams] = useState(null)

  const loadDemoSnapshot = (demoId) => {
    const snap = DEMO_SNAPSHOT_MAP[demoId]
    if (!snap) return
    setErrorMessage('')
    setFallbackDemoId(null)
    setActiveDemoId(snap.id)
    setResult(snap.data)
    setLastParams(null)
    if (typeof window !== 'undefined') {
      const url = new URL(window.location.href)
      url.searchParams.set('demo', snap.id)
      window.history.replaceState({}, '', url.toString())
    }
  }

  const exitDemoMode = () => {
    setActiveDemoId(null)
    setResult(null)
    setErrorMessage('')
    setFallbackDemoId(null)
    if (typeof window !== 'undefined') {
      const url = new URL(window.location.href)
      url.searchParams.delete('demo')
      window.history.replaceState({}, '', url.toString())
    }
  }

  const handleAnalyze = async (files) => {
    setIsLoading(true)
    setErrorMessage('')
    setFallbackDemoId(null)
    setActiveDemoId(null)
    const requestParams = {
      mode: 'resume',
      ...files,
      excludedPrerequisites: files.excludedPrerequisites || [],
    }
    setLastParams(requestParams)
    try {
      const data = await analyzeResume(requestParams)
      setResult(data)
    } catch (error) {
      setErrorMessage(
        `${error.message}. Live resume uploads require the backend server — you can launch an instant pre-computed demo instead.`,
      )
      setFallbackDemoId('ai-ml-nvidia')
    } finally {
      setIsLoading(false)
    }
  }

  const handleAnalyzeProfile = async (profile) => {
    setIsLoading(true)
    setErrorMessage('')
    setFallbackDemoId(null)
    setActiveDemoId(null)
    const requestParams = {
      mode: 'profile',
      ...profile,
      excludedPrerequisites: profile.excludedPrerequisites || [],
    }
    setLastParams(requestParams)
    try {
      const data = await analyzeProfile(requestParams)
      setResult(data)
    } catch (error) {
      setErrorMessage(
        `${error.message}. Live profile analysis requires the backend server — try the instant 2nd-Year CS Student Explorer demo instead.`,
      )
      setFallbackDemoId('student-explorer')
    } finally {
      setIsLoading(false)
    }
  }

  const handleRecalculate = async ({ inferPrerequisites, excludedPrerequisites }) => {
    if (!lastParams || isLoading) return
    if (lastParams.mode === 'profile') {
      await handleAnalyzeProfile({
        ...lastParams,
        inferPrerequisites,
        excludedPrerequisites,
      })
      return
    }
    await handleAnalyze({
      ...lastParams,
      inferPrerequisites,
      excludedPrerequisites,
    })
  }

  return (
    <main className="app-shell">
      <header className="app-header">
        <BrandLogo />
        <p>Resume intelligence for role fit, skill gaps, and roadmap clarity.</p>
      </header>

      <section className="panel demo-launcher">
        <div className="panel-heading">
          <div>
            <span className="eyebrow">Instant Interactive Showcase</span>
            <h3 style={{ margin: '0.15rem 0' }}>Try Live Interactive Demo (Instant — Real Pipeline Output)</h3>
          </div>
          <p className="panel-caption">
            Explore authentic 8-module SkillForge AI outputs with interactive DAG, PCKP budget solver, projects &amp; interview prep.
          </p>
        </div>
        <div className="demo-preset-row">
          {VISIBLE_DEMO_SNAPSHOTS.map((snap) => (
            <button
              key={snap.id}
              type="button"
              className={`demo-preset-btn ${activeDemoId === snap.id ? 'active' : ''}`}
              onClick={() => loadDemoSnapshot(snap.id)}
            >
              <strong>{snap.label}</strong>
              <span>{snap.subtitle}</span>
            </button>
          ))}
          <button
            type="button"
            className={`demo-preset-btn ${!activeDemoId ? 'active' : ''}`}
            onClick={exitDemoMode}
          >
            <strong>Upload Your Own Resume</strong>
            <span>Analyze your PDF/DOCX resume or quick student profile</span>
          </button>
        </div>
      </section>

      {activeDemoId && (
        <div className="demo-banner">
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.6rem', alignItems: 'center' }}>
            <span className="chip" style={{ borderColor: 'var(--accent-1)' }}>
              Interactive Demo Mode
            </span>
            <span>Pre-computed from live SkillForge AI 8-module engine ({DEMO_SNAPSHOT_MAP[activeDemoId]?.inputPreview})</span>
          </div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem', alignItems: 'center' }}>
            <select
              aria-label="Switch demo snapshot"
              value={activeDemoId}
              onChange={(e) => loadDemoSnapshot(e.target.value)}
              className="demo-select"
            >
              {VISIBLE_DEMO_SNAPSHOTS.map((snap) => (
                <option key={snap.id} value={snap.id}>
                  {snap.label}
                </option>
              ))}
            </select>
          </div>
        </div>
      )}

      {!activeDemoId && (
        <UploadCard
          onAnalyze={handleAnalyze}
          onAnalyzeProfile={handleAnalyzeProfile}
          isLoading={isLoading}
        />
      )}

      {isLoading && <LoadingState />}
      {errorMessage && (
        <div className="error-banner" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem' }}>
          <span>{errorMessage}</span>
          {fallbackDemoId && (
            <button
              type="button"
              className="btn-secondary"
              onClick={() => loadDemoSnapshot(fallbackDemoId)}
            >
              Load {DEMO_SNAPSHOT_MAP[fallbackDemoId]?.label || 'Interactive Demo'}
            </button>
          )}
        </div>
      )}
      {result && (
        <ResultsDashboard
          key={getAnalysisKey(result)}
          data={result}
          analysisKey={getAnalysisKey(result)}
          initialHoursPerWeek={lastParams?.hoursPerWeek}
          initialTargetWeeks={lastParams?.targetWeeks}
          onRecalculate={activeDemoId ? undefined : (lastParams ? handleRecalculate : undefined)}
          isLoading={isLoading}
          isDemoMode={Boolean(activeDemoId)}
        />
      )}
    </main>
  )
}

export default ResumeAnalyzerPage

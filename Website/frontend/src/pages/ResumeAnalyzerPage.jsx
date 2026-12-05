import { useState } from 'react'
import BrandLogo from '../components/BrandLogo'
import LoadingState from '../components/LoadingState'
import ResultsDashboard from '../components/ResultsDashboard'
import UploadCard from '../components/UploadCard'
import { DEMO_SNAPSHOTS, DEMO_SNAPSHOT_MAP } from '../data/demoSnapshots'
import { apiClient, getEffectiveApiBaseUrl, setStoredApiBaseUrl } from '../utils/apiClient'
import { getAnalysisKey } from '../utils/formatting'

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
  const [serverUrlInput, setServerUrlInput] = useState(() => getEffectiveApiBaseUrl())
  const [serverStatus, setServerStatus] = useState('')

  const handleSaveServerUrl = () => {
    setStoredApiBaseUrl(serverUrlInput)
    setServerUrlInput(getEffectiveApiBaseUrl())
    setServerStatus(`Saved endpoint: ${getEffectiveApiBaseUrl()}`)
  }

  const handleResetServerUrl = () => {
    setStoredApiBaseUrl('')
    const fallback = getEffectiveApiBaseUrl()
    setServerUrlInput(fallback)
    setServerStatus(`Reset endpoint to default (${fallback})`)
  }

  const handleTestServer = async () => {
    setStoredApiBaseUrl(serverUrlInput)
    setServerStatus('Checking /health...')
    try {
      const payload = await apiClient.checkHealth()
      setServerStatus(`Connected (${payload?.status || 'ok'}) at ${apiClient.baseUrl}`)
    } catch (err) {
      setServerStatus(`Unreachable (${err.message}) at ${apiClient.baseUrl}`)
    }
  }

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
      const data = await apiClient.analyzeResume(requestParams)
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
      const data = await apiClient.analyzeProfile(requestParams)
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
        <>
          <UploadCard
            onAnalyze={handleAnalyze}
            onAnalyzeProfile={handleAnalyzeProfile}
            isLoading={isLoading}
          />
          <details className="panel" style={{ maxWidth: '700px', margin: '0 auto 1.25rem', padding: '0.85rem 1.15rem' }}>
            <summary style={{ cursor: 'pointer', fontSize: '0.88rem', color: 'var(--muted)', fontWeight: 600 }}>
              Local / Mobile Backend Endpoint ({apiClient.baseUrl})
            </summary>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem', marginTop: '0.75rem', alignItems: 'center' }}>
              <input
                type="url"
                value={serverUrlInput}
                onChange={(e) => setServerUrlInput(e.target.value)}
                placeholder="http://10.0.2.2:8000 or http://192.168.1.10:8000"
                aria-label="Backend server URL"
                style={{
                  flex: '1 1 240px',
                  padding: '0.45rem 0.7rem',
                  borderRadius: '10px',
                  border: '1px solid var(--stroke)',
                  background: 'rgba(13, 19, 36, 0.9)',
                  color: 'var(--text)',
                  fontSize: '0.85rem',
                }}
              />
              <button type="button" className="secondary-btn" onClick={handleSaveServerUrl}>
                Save
              </button>
              <button type="button" className="secondary-btn" onClick={handleTestServer}>
                Test /health
              </button>
              <button type="button" className="secondary-btn" onClick={handleResetServerUrl}>
                Reset
              </button>
            </div>
            {serverStatus && (
              <p className="panel-caption" style={{ margin: '0.5rem 0 0', fontSize: '0.8rem' }}>
                {serverStatus}
              </p>
            )}
          </details>
        </>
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

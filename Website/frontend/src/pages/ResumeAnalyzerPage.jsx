import { useState } from 'react'
import BrandLogo from '../components/BrandLogo'
import LoadingState from '../components/LoadingState'
import ResultsDashboard from '../components/ResultsDashboard'
import UploadCard from '../components/UploadCard'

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

function ResumeAnalyzerPage() {
  const [isLoading, setIsLoading] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')
  const [result, setResult] = useState(null)
  const [lastParams, setLastParams] = useState(null)

  const handleAnalyze = async (files) => {
    setIsLoading(true)
    setErrorMessage('')
    const requestParams = { ...files, excludedPrerequisites: files.excludedPrerequisites || [] }
    setLastParams(requestParams)
    try {
      const data = await analyzeResume(requestParams)
      setResult(data)
    } catch (error) {
      setErrorMessage(error.message)
    } finally {
      setIsLoading(false)
    }
  }

  const handleRecalculate = async ({ inferPrerequisites, excludedPrerequisites }) => {
    if (!lastParams || isLoading) return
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

      <UploadCard onAnalyze={handleAnalyze} isLoading={isLoading} />

      {isLoading && <LoadingState />}
      {errorMessage && <div className="error-banner">{errorMessage}</div>}
      {result && (
        <ResultsDashboard
          data={result}
          onRecalculate={lastParams ? handleRecalculate : undefined}
          isLoading={isLoading}
        />
      )}
    </main>
  )
}

export default ResumeAnalyzerPage

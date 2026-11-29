import { useRef, useState } from 'react'

const ACCEPTED_TYPES = '.pdf,.docx'

const JD_MODES = [
  { id: 'text', label: 'Paste JD Text' },
  { id: 'file', label: 'Upload JD File' },
  { id: 'none', label: 'Explore Career Fit (No JD)' },
]

function UploadCard({ onAnalyze, isLoading }) {
  const resumeInputRef = useRef(null)
  const jdInputRef = useRef(null)
  const [selectedResume, setSelectedResume] = useState(null)
  const [selectedJd, setSelectedJd] = useState(null)
  const [jdText, setJdText] = useState('')
  const [jdMode, setJdMode] = useState('text')
  const [inferPrerequisites, setInferPrerequisites] = useState(true)
  const [dragActive, setDragActive] = useState(false)

  const onFilePicked = (file, type) => {
    if (!file) return
    const fileName = file.name.toLowerCase()
    if (!fileName.endsWith('.pdf') && !fileName.endsWith('.docx')) {
      return
    }
    if (type === 'resume') {
      setSelectedResume(file)
      return
    }
    setSelectedJd(file)
  }

  const handleDrop = (event) => {
    event.preventDefault()
    setDragActive(false)
    const [file] = event.dataTransfer.files || []
    onFilePicked(file, 'resume')
  }

  const handleAnalyze = () => {
    if (!selectedResume || isLoading) return
    onAnalyze({
      resumeFile: selectedResume,
      jdFile: selectedJd,
      jdText,
      jdMode,
      inferPrerequisites,
    })
  }

  const handleDropzoneKeyDown = (event) => {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault()
      resumeInputRef.current?.click()
    }
  }

  return (
    <div className="upload-card">
      <h2>Upload Your Resume</h2>
      <p>
        Drop a resume and optionally provide a job description to generate role fit, gap analysis,
        and roadmap visuals. Supported formats: PDF or DOCX, up to 15 MB.
      </p>
      <button
        type="button"
        className="secondary-btn"
        aria-label="Choose resume file (PDF or DOCX, up to 15 MB)"
        onClick={() => resumeInputRef.current?.click()}
      >
        Choose Resume
      </button>
      <div
        role="button"
        tabIndex={0}
        aria-label="Resume dropzone. Press Enter or Space to browse for a PDF or DOCX file up to 15 MB."
        className={`dropzone ${dragActive ? 'drag-active' : ''}`}
        onClick={() => resumeInputRef.current?.click()}
        onKeyDown={handleDropzoneKeyDown}
        onDragOver={(event) => {
          event.preventDefault()
          setDragActive(true)
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={handleDrop}
      >
        <span>
          {selectedResume
            ? selectedResume.name
            : 'Drag and drop resume here (PDF or DOCX, up to 15 MB)'}
        </span>
      </div>
      <input
        ref={resumeInputRef}
        hidden
        type="file"
        accept={ACCEPTED_TYPES}
        onChange={(event) => onFilePicked(event.target.files?.[0], 'resume')}
      />

      <div className="jd-section">
        <div className="jd-mode-tabs" role="tablist" aria-label="Job description input mode">
          {JD_MODES.map((mode) => (
            <button
              key={mode.id}
              type="button"
              role="tab"
              aria-selected={jdMode === mode.id}
              className={`jd-tab-btn ${jdMode === mode.id ? 'active' : ''}`}
              onClick={() => setJdMode(mode.id)}
            >
              {mode.label}
            </button>
          ))}
        </div>

        {jdMode === 'text' && (
          <textarea
            className="jd-textarea"
            rows={5}
            value={jdText}
            onChange={(event) => setJdText(event.target.value)}
            placeholder="Paste job description text from LinkedIn, Greenhouse, Lever..."
            aria-label="Job description text"
          />
        )}

        {jdMode === 'file' && (
          <div className="jd-upload-row">
            <button
              type="button"
              className="secondary-btn"
              aria-label="Upload job description file (PDF or DOCX, up to 15 MB)"
              onClick={() => jdInputRef.current?.click()}
            >
              Upload Job Description
            </button>
            <span className="jd-file-name">
              {selectedJd
                ? selectedJd.name
                : 'Choose a PDF or DOCX job description (up to 15 MB)'}
            </span>
          </div>
        )}

        {jdMode === 'none' && (
          <p className="jd-none-note">
            Career Discovery mode analyzes your resume directly to recommend best-fit roles and
            highlight your strongest skills without a target JD.
          </p>
        )}
      </div>

      <label
        style={{
          display: 'flex',
          alignItems: 'flex-start',
          gap: '0.55rem',
          marginTop: '0.85rem',
          textAlign: 'left',
          fontSize: '0.88rem',
          color: 'var(--muted)',
          cursor: 'pointer',
        }}
      >
        <input
          type="checkbox"
          checked={inferPrerequisites}
          onChange={(event) => setInferPrerequisites(event.target.checked)}
          style={{ marginTop: '0.2rem' }}
        />
        <span>
          <strong style={{ color: 'var(--text)' }}>Show &amp; credit implied prerequisites</strong>
          {' '}(e.g., PyTorch → NumPy, Pandas, Python — uncheck for strict explicit-only evaluation)
        </span>
      </label>

      <input
        ref={jdInputRef}
        hidden
        type="file"
        accept={ACCEPTED_TYPES}
        onChange={(event) => onFilePicked(event.target.files?.[0], 'jd')}
      />
      <button
        type="button"
        className="primary-btn"
        aria-label="Generate insight dashboard from uploaded resume"
        onClick={handleAnalyze}
        disabled={!selectedResume || isLoading}
      >
        {isLoading ? 'Analyzing...' : 'Generate Insight Dashboard'}
      </button>
    </div>
  )
}

export default UploadCard

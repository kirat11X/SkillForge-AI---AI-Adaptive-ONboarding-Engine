import { useEffect, useRef, useState } from 'react'
import { apiClient } from '../utils/apiClient'

const ACCEPTED_TYPES = '.pdf,.docx'

const ENTRY_MODES = [
  { id: 'resume', label: 'Upload Resume' },
  { id: 'profile', label: 'Quick Student Profile' },
]

const JD_MODES = [
  { id: 'text', label: 'Paste JD Text' },
  { id: 'file', label: 'Upload JD File' },
  { id: 'none', label: 'Explore Career Fit (No JD)' },
]

const INTEREST_CHIPS = [
  'AI/ML',
  'Web Dev',
  'Cloud/DevOps',
  'Data Science',
  'Cybersecurity',
  'Systems',
]

const QUICK_SKILL_CHIPS = [
  'Python',
  'JavaScript',
  'SQL',
  'Git',
  'HTML/CSS',
  'Java',
  'C++',
  'React',
  'Docker',
  'Linux',
]

const DEFAULT_CAREER_GOAL = 'Not sure — Discover Career Paths'

const FALLBACK_GROUPED_ROLES = {
  'Software & AI/ML': [
    'AI Engineer',
    'Full Stack Developer',
    'Data Scientist',
    'Backend Engineer',
    'DevOps Engineer',
    'Frontend Developer',
    'Security Analyst',
  ],
  'Accountancy & Finance': [
    'Chartered Accountant',
    'Accountants and Auditors',
    'Financial Analysts',
    'Investment Banking & Valuation Analyst',
    'Financial Risk Specialists',
  ],
  'Management & Strategy': [
    'Management Analysts',
    'Product Manager',
    'Marketing Managers',
    'Human Resources Managers',
    'Supply Chain Manager',
  ],
  'Core Engineering & Architecture': [
    'Mechanical Design Engineer',
    'Structural Design Engineer',
    'Electrical Design Engineer',
    'Electronics & VLSI Engineer',
    'Chemical Process Engineer',
    'Aerospace Systems Engineer',
    'Architects',
  ],
  'Arts, Media & Law': [
    'Graphic Designers',
    'Film and Video Editors',
    'Special Effects Artists and Animators',
    'Lawyers',
  ],
}

const EXPERIENCE_LEVELS = ['Beginner', 'Intermediate', 'Advanced']

function parseCommaList(text) {
  return String(text || '')
    .split(',')
    .map((item) => item.trim())
    .filter(Boolean)
}

function UploadCard({ onAnalyze, onAnalyzeProfile, isLoading }) {
  const resumeInputRef = useRef(null)
  const jdInputRef = useRef(null)
  const [entryMode, setEntryMode] = useState('resume')
  const [selectedResume, setSelectedResume] = useState(null)
  const [selectedJd, setSelectedJd] = useState(null)
  const [jdText, setJdText] = useState('')
  const [jdMode, setJdMode] = useState('text')
  const [inferPrerequisites, setInferPrerequisites] = useState(true)
  const [dragActive, setDragActive] = useState(false)

  // Quick Student Profile state
  const [education, setEducation] = useState('')
  const [selectedInterests, setSelectedInterests] = useState([])
  const [customInterests, setCustomInterests] = useState('')
  const [skillsText, setSkillsText] = useState('')
  const [careerGoal, setCareerGoal] = useState(DEFAULT_CAREER_GOAL)
  const [groupedRoles, setGroupedRoles] = useState(FALLBACK_GROUPED_ROLES)
  const [roleFilter, setRoleFilter] = useState('')
  const [experienceLevel, setExperienceLevel] = useState('Beginner')
  const [hoursPerWeek, setHoursPerWeek] = useState(10)
  const [targetWeeks, setTargetWeeks] = useState(12)

  useEffect(() => {
    let active = true
    const controller = new AbortController()
    apiClient
      .fetchRoles({ signal: controller.signal })
      .then((payload) => {
        if (active && payload?.grouped && Object.keys(payload.grouped).length > 0) {
          setGroupedRoles(payload.grouped)
        }
      })
      .catch(() => {
        // Keep multi-domain fallback roles in offline / Vercel Demo Mode
      })
    return () => {
      active = false
      controller.abort()
    }
  }, [])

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

  const toggleInterest = (chip) => {
    setSelectedInterests((prev) =>
      prev.includes(chip) ? prev.filter((item) => item !== chip) : [...prev, chip],
    )
  }

  const currentSkillList = parseCommaList(skillsText)
  const currentSkillLower = new Set(currentSkillList.map((s) => s.toLowerCase()))

  const toggleQuickSkill = (chip) => {
    const exists = currentSkillLower.has(chip.toLowerCase())
    if (exists) {
      const filtered = currentSkillList.filter((s) => s.toLowerCase() !== chip.toLowerCase())
      setSkillsText(filtered.join(', '))
    } else {
      setSkillsText([...currentSkillList, chip].join(', '))
    }
  }

  const mergedInterests = Array.from(
    new Set([...selectedInterests, ...parseCommaList(customInterests)]),
  )

  const canSubmitProfile =
    Boolean(education.trim() || mergedInterests.length > 0 || currentSkillList.length > 0) &&
    !isLoading

  const handleAnalyzeProfile = () => {
    if (!canSubmitProfile || !onAnalyzeProfile) return
    onAnalyzeProfile({
      education: education.trim(),
      interests: mergedInterests,
      currentSkills: currentSkillList,
      careerGoal,
      experienceLevel,
      hoursPerWeek: Math.max(1, Math.min(60, Number(hoursPerWeek) || 10)),
      targetWeeks: Math.max(1, Math.min(52, Number(targetWeeks) || 12)),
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
      <div className="entry-mode-tabs" role="tablist" aria-label="Onboarding mode">
        {ENTRY_MODES.map((mode) => (
          <button
            key={mode.id}
            type="button"
            role="tab"
            aria-selected={entryMode === mode.id}
            className={`entry-mode-btn ${entryMode === mode.id ? 'active' : ''}`}
            onClick={() => setEntryMode(mode.id)}
          >
            {mode.label}
          </button>
        ))}
      </div>

      {entryMode === 'resume' ? (
        <>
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
        </>
      ) : (
        <div className="profile-form">
          <h2>Quick Student Profile</h2>
          <p>
            No resume? Tell us your background, interests, and available study time to get a
            personalized career roadmap, projects, and weekly schedule.
          </p>

          <div className="profile-field">
            <label htmlFor="profile-education">Education</label>
            <input
              id="profile-education"
              type="text"
              className="profile-input"
              value={education}
              onChange={(event) => setEducation(event.target.value)}
              placeholder="e.g., B.Tech Computer Science, 2nd Year"
            />
          </div>

          <div className="profile-field">
            <label>Interests</label>
            <div className="selectable-chips" role="group" aria-label="Select interests">
              {INTEREST_CHIPS.map((chip) => {
                const active = selectedInterests.includes(chip)
                return (
                  <button
                    key={chip}
                    type="button"
                    aria-pressed={active}
                    className={`select-chip ${active ? 'active' : ''}`}
                    onClick={() => toggleInterest(chip)}
                  >
                    {active ? `✓ ${chip}` : chip}
                  </button>
                )
              })}
            </div>
            <input
              type="text"
              className="profile-input"
              value={customInterests}
              onChange={(event) => setCustomInterests(event.target.value)}
              placeholder="Or add comma-separated interests (e.g., Robotics, FinTech)"
              aria-label="Additional comma-separated interests"
            />
          </div>

          <div className="profile-field">
            <label htmlFor="profile-skills">Current Skills</label>
            <div className="selectable-chips" role="group" aria-label="Quick-add current skills">
              {QUICK_SKILL_CHIPS.map((chip) => {
                const active = currentSkillLower.has(chip.toLowerCase())
                return (
                  <button
                    key={chip}
                    type="button"
                    aria-pressed={active}
                    className={`select-chip ${active ? 'active' : ''}`}
                    onClick={() => toggleQuickSkill(chip)}
                  >
                    {active ? `✓ ${chip}` : `+ ${chip}`}
                  </button>
                )
              })}
            </div>
            <input
              id="profile-skills"
              type="text"
              className="profile-input"
              value={skillsText}
              onChange={(event) => setSkillsText(event.target.value)}
              placeholder="Comma-separated skills (e.g., Python, Git, SQL, React)"
            />
          </div>

          <div className="profile-grid-two">
            <div className="profile-field">
              <label htmlFor="profile-career-goal">Career Goal</label>
              <input
                type="search"
                className="profile-input"
                placeholder="Filter roles (e.g. Chartered Accountant, Mechanical, AI)..."
                aria-label="Filter career roles"
                value={roleFilter}
                onChange={(event) => setRoleFilter(event.target.value)}
                style={{ marginBottom: '0.4rem' }}
              />
              <select
                id="profile-career-goal"
                className="profile-select"
                value={careerGoal}
                onChange={(event) => setCareerGoal(event.target.value)}
              >
                <option value={DEFAULT_CAREER_GOAL}>{DEFAULT_CAREER_GOAL}</option>
                {Object.entries(groupedRoles).map(([domain, domainRoles]) => {
                  const q = roleFilter.trim().toLowerCase()
                  const filtered = q
                    ? domainRoles.filter(
                        (r) => r.toLowerCase().includes(q) || domain.toLowerCase().includes(q),
                      )
                    : domainRoles
                  if (!filtered.length) return null
                  return (
                    <optgroup key={domain} label={domain}>
                      {filtered.map((goal) => (
                        <option key={`${domain}-${goal}`} value={goal}>
                          {goal}
                        </option>
                      ))}
                    </optgroup>
                  )
                })}
              </select>
            </div>

            <div className="profile-field">
              <label>Experience Level</label>
              <div className="segmented-control" role="group" aria-label="Experience level">
                {EXPERIENCE_LEVELS.map((level) => (
                  <button
                    key={level}
                    type="button"
                    aria-pressed={experienceLevel === level}
                    className={`segment-btn ${experienceLevel === level ? 'active' : ''}`}
                    onClick={() => setExperienceLevel(level)}
                  >
                    {level}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <div className="profile-grid-two">
            <div className="profile-field">
              <label htmlFor="profile-hours-week">Available Time (Hours/Week)</label>
              <input
                id="profile-hours-week"
                type="number"
                min={1}
                max={60}
                className="profile-input"
                value={hoursPerWeek}
                onChange={(event) => setHoursPerWeek(event.target.value)}
              />
            </div>

            <div className="profile-field">
              <label htmlFor="profile-target-weeks">Target Timeline (Weeks)</label>
              <input
                id="profile-target-weeks"
                type="number"
                min={1}
                max={52}
                className="profile-input"
                value={targetWeeks}
                onChange={(event) => setTargetWeeks(event.target.value)}
              />
            </div>
          </div>

          <label
            style={{
              display: 'flex',
              alignItems: 'flex-start',
              gap: '0.55rem',
              marginTop: '0.5rem',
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
              {' '}(e.g., PyTorch → NumPy, Pandas, Python)
            </span>
          </label>

          <button
            type="button"
            className="primary-btn"
            aria-label="Generate insight dashboard from student profile"
            onClick={handleAnalyzeProfile}
            disabled={!canSubmitProfile}
          >
            {isLoading ? 'Analyzing Profile...' : 'Generate Insight Dashboard'}
          </button>
        </div>
      )}
    </div>
  )
}

export default UploadCard

import { useState } from 'react'

function difficultyClass(difficulty) {
  const norm = String(difficulty || '').toLowerCase()
  if (norm.includes('beginner') || norm.includes('easy')) return 'difficulty-beginner'
  if (norm.includes('advanced') || norm.includes('hard')) return 'difficulty-advanced'
  return 'difficulty-intermediate'
}

function InterviewPrepPanel({
  interviewPrep,
  checkedChecklistIds = [],
  onToggleChecklistItem,
}) {
  const [expandedMap, setExpandedMap] = useState({})

  if (!interviewPrep) return null

  const questions = Array.isArray(interviewPrep)
    ? interviewPrep
    : interviewPrep.questions || interviewPrep.practiceQuestions || []

  const checklist = Array.isArray(interviewPrep)
    ? []
    : interviewPrep.checklist || interviewPrep.preparationChecklist || []

  if (questions.length === 0 && checklist.length === 0) {
    return null
  }

  const toggleQuestion = (key) => {
    setExpandedMap((prev) => ({
      ...prev,
      [key]: !prev[key],
    }))
  }

  return (
    <div className="panel interview-prep-panel">
      <div className="panel-heading">
        <div>
          <span className="eyebrow">Interview &amp; opportunity readiness</span>
          <h3>Interview &amp; Opportunity Prep</h3>
        </div>
        <p className="panel-caption">
          Practice targeted questions for your gap skills and track your application checklist.
        </p>
      </div>

      <div className="interview-prep-grid">
        {questions.length > 0 && (
          <div className="interview-questions-col">
            <h4 className="interview-col-title">Practice Questions ({questions.length})</h4>
            <div className="interview-question-list">
              {questions.map((item, idx) => {
                const qKey = String(item.id || `q-${idx}`)
                const isOpen = Boolean(expandedMap[qKey])
                const questionText = item.question || item.prompt || `Practice Question ${idx + 1}`
                const skillTag = item.skill || item.gapSkill || item.targetSkill
                const difficulty = item.difficulty || 'Intermediate'
                const tip = item.tip || item.answerTip || item.guidance || item.answerFramework

                return (
                  <div key={qKey} className={`interview-question-card ${isOpen ? 'open' : ''}`}>
                    <button
                      type="button"
                      className="interview-question-trigger"
                      aria-expanded={isOpen}
                      onClick={() => toggleQuestion(qKey)}
                    >
                      <div className="interview-question-main">
                        <div className="interview-question-tags">
                          {skillTag && <span className="chip subtle">{skillTag}</span>}
                          <span className={`chip subtle ${difficultyClass(difficulty)}`}>
                            {difficulty}
                          </span>
                        </div>
                        <span className="interview-question-text">{questionText}</span>
                      </div>
                      <span className="interview-chevron" aria-hidden="true">
                        {isOpen ? '−' : '+'}
                      </span>
                    </button>

                    {isOpen && (
                      <div className="interview-question-body">
                        {tip ? (
                          <div className="interview-tip-box">
                            <strong>Actionable Answer Tip:</strong>
                            <p>{tip}</p>
                          </div>
                        ) : (
                          <p className="panel-caption">
                            Structure your answer with Situation, Task, Action, and measurable Result.
                          </p>
                        )}
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          </div>
        )}

        {checklist.length > 0 && (
          <div className="interview-checklist-col">
            <h4 className="interview-col-title">
              Preparation Checklist (
              {checklist.filter((c, i) => checkedChecklistIds.includes(String(c.id || c.label || c.title || `chk-${i}`))).length}
              /{checklist.length})
            </h4>
            <div className="interview-checklist">
              {checklist.map((item, idx) => {
                const text = typeof item === 'string' ? item : item.label || item.title || item.task
                const itemId = String(item?.id || text || `chk-${idx}`)
                const checked = checkedChecklistIds.includes(itemId)
                return (
                  <label
                    key={itemId}
                    className={`interview-checklist-item ${checked ? 'checked' : ''}`}
                  >
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() => onToggleChecklistItem && onToggleChecklistItem(itemId)}
                    />
                    <span>{text}</span>
                  </label>
                )
              })}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

export default InterviewPrepPanel

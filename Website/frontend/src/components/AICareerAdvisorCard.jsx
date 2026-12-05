import { useState } from 'react'

export default function AICareerAdvisorCard({
  advisorData,
  verifiedPrerequisites,
  inferPrerequisites = true,
  onRecalculate,
  isLoading = false,
}) {
  const prereqs = verifiedPrerequisites || advisorData?.verified_prerequisites || []
  const [confirmedMap, setConfirmedMap] = useState({})
  const [applyPrereqs, setApplyPrereqs] = useState(Boolean(inferPrerequisites))
  const [showAllPrereqs, setShowAllPrereqs] = useState(false)
  if (!advisorData || !advisorData.summary) return null
  const { summary, source, model, provenance, modelUsed, aiGenerated, advisoryNotice } = advisorData

  const getKey = (p) => String(p.raw_skill || p.skill || '').toLowerCase()
  const isConfirmed = (p) => confirmedMap[getKey(p)] !== false
  const confirmedCount = prereqs.filter((p) => isConfirmed(p)).length
  const excludedList = prereqs.filter((p) => !isConfirmed(p)).map((p) => getKey(p))

  return (
    <div
      className="panel advisor-panel"
      style={{
        border: '1px solid rgba(84, 215, 255, 0.35)',
        background: 'linear-gradient(135deg, rgba(13, 19, 35, 0.95), rgba(20, 28, 55, 0.85))',
      }}
    >
      <div
        className="panel-heading"
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'flex-start',
          flexWrap: 'wrap',
          gap: '0.8rem',
        }}
      >
        <div>
          <span className="eyebrow" style={{ color: 'var(--accent-1)' }}>
            Human Executive Brief
          </span>
          <h3 style={{ margin: '0.2rem 0' }}>AI Career Advisor Summary</h3>
          <p className="panel-caption">Simplified diagnosis & actionable next steps</p>
        </div>
        <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', flexWrap: 'wrap' }}>
          <span
            className="chip"
            style={{
              background: aiGenerated || source === 'gemini' ? 'rgba(84, 215, 255, 0.15)' : 'rgba(110, 85, 255, 0.15)',
              borderColor: aiGenerated || source === 'gemini' ? 'var(--accent-1)' : 'var(--accent-2)',
              color: 'var(--text)',
            }}
          >
            {provenance === 'gemini' || source === 'gemini' ? '✨ Powered by Gemini' : '⚡ Local Synthesis'}
          </span>
          <span className="chip subtle" style={{ fontSize: '0.78rem' }}>
            {modelUsed || model}
          </span>
          {provenance && (
            <span className="chip subtle" style={{ fontSize: '0.74rem' }}>
              {provenance}
            </span>
          )}
        </div>
      </div>

      {advisoryNotice && (
        <div className="provenance-banner">
          {advisoryNotice}
        </div>
      )}

      <div style={{ marginTop: '1rem', display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        <div
          style={{
            padding: '1rem',
            borderRadius: '16px',
            background: 'rgba(255, 255, 255, 0.03)',
            borderLeft: '3px solid var(--accent-1)',
          }}
        >
          <strong style={{ display: 'block', marginBottom: '0.35rem', color: 'var(--accent-1)' }}>
            The Verdict
          </strong>
          <p style={{ margin: 0, lineHeight: 1.6, color: 'var(--text)' }}>{summary.bottom_line}</p>
        </div>

        {!inferPrerequisites && onRecalculate && (
          <div
            style={{
              padding: '0.75rem 1rem',
              borderRadius: '14px',
              background: 'rgba(255, 255, 255, 0.03)',
              border: '1px solid var(--stroke)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              flexWrap: 'wrap',
              gap: '0.7rem',
            }}
          >
            <span style={{ fontSize: '0.88rem', color: 'var(--muted)' }}>
              Strict explicit-only mode: implied prerequisites are hidden and not credited.
            </span>
            <button
              type="button"
              className="secondary-btn"
              disabled={isLoading}
              onClick={() => onRecalculate({ inferPrerequisites: true, excludedPrerequisites: [] })}
            >
              {isLoading ? 'Recalculating...' : 'Show & Apply Implied Prerequisites'}
            </button>
          </div>
        )}

        {inferPrerequisites && summary.prerequisites_acknowledged && (
          <div
            style={{
              padding: '0.9rem 1rem',
              borderRadius: '14px',
              background: 'rgba(34, 197, 94, 0.08)',
              border: '1px solid rgba(34, 197, 94, 0.25)',
            }}
          >
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                flexWrap: 'wrap',
                gap: '0.5rem',
                marginBottom: '0.4rem',
              }}
            >
              <span style={{ color: 'var(--success)', fontWeight: 700 }}>
                ✓ Verified Prerequisites Satisfied
              </span>
              {onRecalculate && (
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', flexWrap: 'wrap' }}>
                  <label style={{ display: 'inline-flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.8rem', color: 'var(--muted)', cursor: 'pointer' }}>
                    <input
                      type="checkbox"
                      checked={applyPrereqs}
                      onChange={(e) => setApplyPrereqs(e.target.checked)}
                    />
                    <span>Show/Apply implied prerequisites</span>
                  </label>
                  <button
                    type="button"
                    className="secondary-btn"
                    style={{ padding: '0.35rem 0.75rem', fontSize: '0.8rem' }}
                    disabled={isLoading}
                    onClick={() =>
                      onRecalculate({
                        inferPrerequisites: applyPrereqs,
                        excludedPrerequisites: applyPrereqs ? excludedList : [],
                      })
                    }
                  >
                    {isLoading ? 'Recalculating...' : 'Recalculate'}
                  </button>
                </div>
              )}
            </div>
            <p style={{ margin: '0 0 0.5rem', fontSize: '0.92rem', color: 'var(--muted)', lineHeight: 1.5 }}>
              {summary.prerequisites_acknowledged}
            </p>
            {prereqs.length > 0 && (
              <div style={{ marginTop: '0.5rem' }}>
                <div style={{ fontSize: '0.78rem', color: 'var(--muted)', marginBottom: '0.35rem' }}>
                  Confirmed {confirmedCount}/{prereqs.length} implied prerequisites
                  {prereqs.length > 10 && !showAllPrereqs ? ` — showing 10 of ${prereqs.length}` : ''}
                  {' '}(uncheck any to review, then click Recalculate):
                </div>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem' }}>
                  {(showAllPrereqs ? prereqs : prereqs.slice(0, 10)).map((p) => {
                    const checked = isConfirmed(p)
                    const key = getKey(p)
                    return (
                      <label
                        key={p.skill}
                        className="chip"
                        style={{
                          fontSize: '0.75rem',
                          cursor: 'pointer',
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: '0.3rem',
                          background: checked ? 'rgba(34, 197, 94, 0.14)' : 'rgba(255, 255, 255, 0.05)',
                          borderColor: checked ? 'rgba(34, 197, 94, 0.35)' : 'var(--stroke)',
                          opacity: checked ? 1 : 0.72,
                        }}
                        title={p.reason}
                      >
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() =>
                            setConfirmedMap((prev) => ({
                              ...prev,
                              [key]: !checked,
                            }))
                          }
                        />
                        <span>{p.skill} (via {p.implied_by})</span>
                      </label>
                    )
                  })}
                </div>
                {prereqs.length > 10 && (
                  <button
                    type="button"
                    className="secondary-btn"
                    style={{ marginTop: '0.55rem', padding: '0.32rem 0.7rem', fontSize: '0.78rem' }}
                    onClick={() => setShowAllPrereqs((prev) => !prev)}
                  >
                    {showAllPrereqs ? 'Show fewer' : `Show all ${prereqs.length} prerequisites`}
                  </button>
                )}
              </div>
            )}
          </div>
        )}

        {summary.immediate_focus && summary.immediate_focus.length > 0 && (
          <div>
            <strong
              style={{
                display: 'block',
                marginBottom: '0.5rem',
                color: 'var(--accent-3)',
                fontSize: '0.95rem',
              }}
            >
              Immediate Priority Focus (Next 2-4 Weeks)
            </strong>
            <div
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))',
                gap: '0.7rem',
              }}
            >
              {summary.immediate_focus.map((item, idx) => (
                <div
                  key={idx}
                  style={{
                    padding: '0.75rem 0.9rem',
                    borderRadius: '12px',
                    background: 'rgba(255, 255, 255, 0.02)',
                    border: '1px solid var(--stroke)',
                    display: 'flex',
                    gap: '0.6rem',
                    alignItems: 'flex-start',
                  }}
                >
                  <span
                    style={{
                      background: 'var(--accent-2)',
                      color: '#fff',
                      borderRadius: '50%',
                      width: '20px',
                      height: '20px',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      fontSize: '0.75rem',
                      flexShrink: 0,
                      marginTop: '2px',
                    }}
                  >
                    {idx + 1}
                  </span>
                  <span style={{ fontSize: '0.9rem', lineHeight: 1.4 }}>{item}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {summary.interview_tip && (
          <div
            style={{
              padding: '0.85rem 1rem',
              borderRadius: '14px',
              background: 'rgba(250, 204, 21, 0.06)',
              border: '1px solid rgba(250, 204, 21, 0.2)',
            }}
          >
            <strong
              style={{
                display: 'block',
                color: 'var(--gold)',
                marginBottom: '0.25rem',
                fontSize: '0.88rem',
              }}
            >
              💡 Tactical Interview Strategy
            </strong>
            <p style={{ margin: 0, fontSize: '0.9rem', color: 'var(--text)', lineHeight: 1.5 }}>
              {summary.interview_tip}
            </p>
          </div>
        )}
      </div>
    </div>
  )
}

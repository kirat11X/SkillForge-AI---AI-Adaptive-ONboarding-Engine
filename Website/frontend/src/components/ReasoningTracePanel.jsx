function ReasoningBucket({ title, entries, keyPrefix, showPhase = false }) {
  if (!entries?.length) return null
  return (
    <div>
      <strong style={{ display: 'block', marginBottom: '0.45rem' }}>{title}</strong>
      <div className="roadmap-list">
        {entries.map((entry, idx) => (
          <article className="roadmap-item" key={`${keyPrefix}-${entry.skill || idx}`}>
            <div className="roadmap-item-top">
              <strong>{entry.heading || entry.skill}</strong>
              {showPhase && entry.phase && <span className="chip subtle phase-pill">{entry.phase}</span>}
            </div>
            <ul className="reason-list compact">
              {(entry.reasoningTrace || []).map((line, lineIdx) => (
                <li key={`${keyPrefix}-${idx}-${lineIdx}`}>{line}</li>
              ))}
            </ul>
          </article>
        ))}
      </div>
    </div>
  )
}

export default function ReasoningTracePanel({ reasoningTrace }) {
  if (!reasoningTrace) return null
  const jdQual = reasoningTrace.jdQualification || {}
  const perspective = reasoningTrace.decisionPerspective || {}
  const roadmapReasoning = reasoningTrace.roadmapReasoning || []
  const contrastReasoning = reasoningTrace.contrastReasoning || []

  const hasContent =
    jdQual.verdictLabel ||
    jdQual.summary ||
    perspective.roadmapPolicy ||
    roadmapReasoning.length > 0 ||
    contrastReasoning.length > 0

  if (!hasContent) return null

  const coveragePercent =
    typeof jdQual.coverageRatio === 'number'
      ? `${(jdQual.coverageRatio * 100).toFixed(1)}%`
      : null

  return (
    <div className="panel">
      <div className="panel-heading">
        <div>
          <span className="eyebrow">Module 8 explainability</span>
          <h3>Explainability &amp; Reasoning Trace</h3>
        </div>
        {reasoningTrace.summaryLine && (
          <p className="panel-caption">{reasoningTrace.summaryLine}</p>
        )}
      </div>

      <div style={{ display: 'grid', gap: '1rem', marginTop: '0.75rem' }}>
        {(jdQual.verdictLabel || jdQual.summary || coveragePercent) && (
          <div
            style={{
              padding: '0.9rem 1rem',
              borderRadius: '14px',
              background: 'rgba(255, 255, 255, 0.03)',
              border: '1px solid var(--stroke)',
            }}
          >
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem', alignItems: 'center', marginBottom: '0.4rem' }}>
              <strong>JD Qualification</strong>
              {jdQual.verdictLabel && <span className="chip">{jdQual.verdictLabel}</span>}
              {coveragePercent && <span className="chip subtle">Coverage: {coveragePercent}</span>}
            </div>
            {jdQual.summary && (
              <p style={{ margin: '0 0 0.4rem', fontSize: '0.92rem' }}>{jdQual.summary}</p>
            )}
            {Array.isArray(jdQual.reasoningTrace) && jdQual.reasoningTrace.length > 0 && (
              <ul className="reason-list compact">
                {jdQual.reasoningTrace.map((line, idx) => (
                  <li key={`jd-qual-${idx}`}>{line}</li>
                ))}
              </ul>
            )}
          </div>
        )}

        {(perspective.roadmapPolicy || perspective.selectionReason || perspective.bestFitRole) && (
          <div
            style={{
              padding: '0.9rem 1rem',
              borderRadius: '14px',
              background: 'rgba(255, 255, 255, 0.03)',
              border: '1px solid var(--stroke)',
            }}
          >
            <strong style={{ display: 'block', marginBottom: '0.35rem' }}>Decision Perspective</strong>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem', marginBottom: '0.4rem' }}>
              {perspective.bestFitRole && (
                <span className="chip subtle">Best-fit role: {perspective.bestFitRole}</span>
              )}
              {perspective.targetJdRole && perspective.targetJdRole !== 'Unknown' && (
                <span className="chip subtle">Target JD: {perspective.targetJdRole}</span>
              )}
            </div>
            {perspective.roadmapPolicy && (
              <p style={{ margin: '0 0 0.25rem', fontSize: '0.9rem' }}>{perspective.roadmapPolicy}</p>
            )}
            {perspective.selectionReason && (
              <p className="panel-caption" style={{ margin: 0 }}>{perspective.selectionReason}</p>
            )}
          </div>
        )}

        <ReasoningBucket
          title="Roadmap Reasoning"
          entries={roadmapReasoning}
          keyPrefix="rm-reason"
          showPhase
        />
        <ReasoningBucket
          title="Deferred / Contrast Reasoning"
          entries={contrastReasoning}
          keyPrefix="contrast"
        />
      </div>
    </div>
  )
}

function formatNum(value) {
  return Number(value || 0).toFixed(2).replace(/\.00$/, '')
}

export default function SkillInspectorDrawer({
  skillName,
  gapEntry,
  resumeEntry,
  roadmapEntry,
  reasoningEntries = [],
  isKnown = false,
  onToggleKnown,
  onClose,
}) {
  if (!skillName) return null

  const evidenceList = resumeEntry?.evidence || []
  const resources = roadmapEntry?.resourceDetails?.length
    ? roadmapEntry.resourceDetails
    : (roadmapEntry?.resources || []).map((title) => ({ title }))

  return (
    <div className="drawer-backdrop" onClick={onClose} role="presentation">
      <aside
        className="skill-drawer"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-label={`Skill Inspector: ${skillName}`}
      >
        <div className="drawer-header">
          <div>
            <span className="eyebrow">Skill Inspector</span>
            <h3 style={{ margin: '0.2rem 0 0' }}>{skillName}</h3>
          </div>
          <button type="button" className="btn-secondary" onClick={onClose}>
            Close
          </button>
        </div>

        <div className="drawer-controls">
          <label className="drawer-known-toggle">
            <input
              type="checkbox"
              checked={isKnown}
              onChange={() => onToggleKnown && onToggleKnown(skillName)}
            />
            <span>Mark as Known (update budget plan)</span>
          </label>
          {roadmapEntry?.phase && <span className="chip subtle">{roadmapEntry.phase}</span>}
          {roadmapEntry?.estimatedHours != null && (
            <span className="chip subtle">{roadmapEntry.estimatedHours}h est.</span>
          )}
        </div>

        {gapEntry && (
          <div className="drawer-section">
            <h4>Direct vs. Growth-Adjusted Gap</h4>
            <div className="drawer-metrics">
              <div className="metric-box">
                <span>Direct Gap</span>
                <strong>{formatNum(gapEntry.directGapScore ?? gapEntry.gapScore)}</strong>
              </div>
              <div className="metric-box">
                <span>Adjusted Gap</span>
                <strong>{formatNum(gapEntry.adjustedGapScore ?? gapEntry.gapScore)}</strong>
              </div>
              <div className="metric-box">
                <span>JD Score</span>
                <strong>{formatNum(gapEntry.jdScore)}</strong>
              </div>
              <div className="metric-box">
                <span>Resume Score</span>
                <strong>{formatNum(gapEntry.resumeScore)}</strong>
              </div>
            </div>
          </div>
        )}

        {evidenceList.length > 0 && (
          <div className="drawer-section">
            <h4>Resume Evidence Snippets</h4>
            <ul className="reason-list compact">
              {evidenceList.map((snippet, idx) => (
                <li key={`ev-${idx}`}>{snippet}</li>
              ))}
            </ul>
          </div>
        )}

        {(reasoningEntries.length > 0 || roadmapEntry?.reason) && (
          <div className="drawer-section">
            <h4>Module 8 Reasoning Explanation</h4>
            <ul className="reason-list compact">
              {roadmapEntry?.reason && <li>{roadmapEntry.reason}</li>}
              {reasoningEntries.map((line, idx) => (
                <li key={`rs-${idx}`}>{line}</li>
              ))}
            </ul>
          </div>
        )}

        {resources.length > 0 && (
          <div className="drawer-section">
            <h4>Module 7 Learning Resources</h4>
            <div className="drawer-resources">
              {resources.map((res, idx) => {
                const safeUrl =
                  typeof res.url === 'string' && /^https?:\/\//i.test(res.url.trim())
                    ? res.url.trim()
                    : ''
                const card = (
                  <div className="drawer-resource-card">
                    <strong>
                      {res.title}
                      {safeUrl ? ' ↗' : ''}
                    </strong>
                    <div className="drawer-resource-meta">
                      {res.platform && <span className="chip subtle">{res.platform}</span>}
                      {res.duration && <span className="chip subtle">{res.duration}</span>}
                      {typeof res.free === 'boolean' && (
                        <span className="chip subtle">{res.free ? 'Free' : 'Paid'}</span>
                      )}
                    </div>
                  </div>
                )
                return safeUrl ? (
                  <a
                    key={`res-${idx}`}
                    href={safeUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    style={{ textDecoration: 'none', color: 'inherit' }}
                  >
                    {card}
                  </a>
                ) : (
                  <div key={`res-${idx}`}>{card}</div>
                )
              })}
            </div>
          </div>
        )}
      </aside>
    </div>
  )
}

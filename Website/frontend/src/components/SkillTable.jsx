import { useState } from 'react'
import { formatNumber } from '../utils/formatting'

export default function SkillTable({ title, items, onSelectSkill }) {
  const [expanded, setExpanded] = useState(false)
  const visibleItems = expanded ? items : items.slice(0, 4)

  return (
    <div className="panel skill-table-panel">
      <div className="skill-table-header">
        <h3>{title}</h3>
        {items.length > 0 && <span className="skill-table-hint">Click any row for details</span>}
      </div>
      <div className="skill-table">
        {items.length === 0 && <span className="chip muted">No data</span>}
        {visibleItems.map((item) => (
          <div
            className="skill-row clickable"
            key={`${title}-${item.name}`}
            onClick={() => onSelectSkill && onSelectSkill(item.name)}
            role="button"
            tabIndex={0}
            onKeyDown={(e) => {
              if ((e.key === 'Enter' || e.key === ' ') && onSelectSkill) {
                e.preventDefault()
                onSelectSkill(item.name)
              }
            }}
          >
            <div className="skill-main">
              <strong>{item.name}</strong>
              {'gapScore' in item ? (
                <div className="skill-details">
                  <span className="chip subtle">{item.level || item.status}</span>
                  <span className="chip subtle">
                    JD {formatNumber(item.jdScore)} / Resume {formatNumber(item.resumeScore)}
                  </span>
                </div>
              ) : (
                <div className="skill-details">
                  <span className="chip subtle">{item.taxonomy}</span>
                  <span className="chip subtle">Confidence {formatNumber(item.confidence)}</span>
                </div>
              )}
            </div>
            <span className="badge">{formatNumber(item.gapScore ?? item.score)}</span>
          </div>
        ))}
      </div>
      {items.length > 4 && (
        <button
          type="button"
          className="secondary-btn skill-table-toggle"
          onClick={() => setExpanded((prev) => !prev)}
        >
          {expanded ? 'Show less' : `Show all ${items.length} skills`}
        </button>
      )}
    </div>
  )
}

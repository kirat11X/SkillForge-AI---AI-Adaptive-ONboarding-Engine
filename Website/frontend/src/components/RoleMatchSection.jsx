import { scoreToPercent, splitReason } from '../utils/formatting'

export function GapComparisonBar({ summary }) {
  if (!summary || !summary.totalSkillsCompared) return null

  const segments = [
    { key: 'matched', label: 'Matched', value: summary.matched, className: 'matched' },
    { key: 'partialMatch', label: 'Partial match', value: summary.partialMatch, className: 'partial' },
    { key: 'missing', label: 'Missing', value: summary.missing, className: 'missing' },
  ].filter((item) => item.value > 0)

  return (
    <div className="panel comparison-panel">
      <div className="panel-heading">
        <div>
          <span className="eyebrow">Module 4 comparison</span>
          <h3>Resume vs JD Gap Status</h3>
        </div>
        <p className="panel-caption">
          {summary.totalSkillsCompared} skills compared against the job description.
        </p>
      </div>
      <div className="comparison-bar">
        {segments.map((item) => (
          <div
            key={item.key}
            className={`comparison-segment ${item.className}`}
            style={{ width: `${(item.value / summary.totalSkillsCompared) * 100}%` }}
            title={`${item.label}: ${item.value}`}
          />
        ))}
      </div>
      <div className="comparison-legend">
        {segments.map((item) => (
          <div className="comparison-stat" key={item.key}>
            <span className={`legend-dot ${item.className}`} />
            <strong>{item.value}</strong>
            <span>{item.label}</span>
          </div>
        ))}
        {!!summary.criticalGap && (
          <div className="comparison-stat muted-stat">
            <strong>{summary.criticalGap}</strong>
            <span>Critical gap</span>
          </div>
        )}
        {!!summary.moderateGap && (
          <div className="comparison-stat muted-stat">
            <strong>{summary.moderateGap}</strong>
            <span>Moderate gap</span>
          </div>
        )}
      </div>
    </div>
  )
}

export function CircularMatch({ value, label, accent = 'var(--accent-2)' }) {
  const percent = scoreToPercent(value)
  const style = {
    background: `conic-gradient(${accent} 0 ${percent}%, rgba(255,255,255,0.12) ${percent}% 100%)`,
  }

  return (
    <div className="match-ring-wrap">
      <div className="match-ring" style={style}>
        <div className="match-ring-inner">
          <strong>{percent}%</strong>
          <span>{label}</span>
        </div>
      </div>
    </div>
  )
}

export function RoleCard({ role, featured = false }) {
  const reasonLines = splitReason(role.reason).slice(0, 3)
  return (
    <article className={`role-card ${featured ? 'featured' : ''}`}>
      <div className="role-card-top">
        <div>
          <span className="eyebrow">{featured ? 'Best fit' : 'Role fit'}</span>
          <h3>{role.role}</h3>
        </div>
        <CircularMatch value={role.score} label="match" accent={featured ? 'var(--accent-3)' : 'var(--accent-2)'} />
      </div>
      <div className="role-chip-row">
        {(role.missingCoreSkills || []).slice(0, 3).map((skill) => (
          <span key={`${role.role}-${skill}`} className="chip subtle">
            Missing: {skill}
          </span>
        ))}
      </div>
      <ul className="reason-list">
        {reasonLines.length === 0 && <li>Role fit derived from overlap and scoring signals.</li>}
        {reasonLines.map((line) => (
          <li key={`${role.role}-${line}`}>{line}</li>
        ))}
      </ul>
    </article>
  )
}

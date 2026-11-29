import { useEffect, useMemo, useState } from 'react'
import InterviewPrepPanel from './InterviewPrepPanel'
import ProgressTrackerBar from './ProgressTrackerBar'
import ProjectRecommendations from './ProjectRecommendations'
import RoadmapDag from './RoadmapDag'
import SkillInspectorDrawer from './SkillInspectorDrawer'
import { reoptimizeClientSide } from '../utils/clientReoptimizer'
import WeeklyTimelineTable from './WeeklyTimelineTable'

const API_BASE_URL = (
  import.meta.env.VITE_API_URL || import.meta.env.VITE_API_BASE_URL || '/api'
).replace(/\/$/, '')

function loadSavedProgress(storageKey) {
  try {
    const raw = window.localStorage.getItem(storageKey)
    if (!raw) return { completedSkills: [], completedProjectIds: [], checkedChecklistIds: [] }
    const parsed = JSON.parse(raw)
    return {
      completedSkills: Array.isArray(parsed.completedSkills) ? parsed.completedSkills : [],
      completedProjectIds: Array.isArray(parsed.completedProjectIds) ? parsed.completedProjectIds : [],
      checkedChecklistIds: Array.isArray(parsed.checkedChecklistIds) ? parsed.checkedChecklistIds : [],
    }
  } catch {
    return { completedSkills: [], completedProjectIds: [], checkedChecklistIds: [] }
  }
}

function scoreToPercent(value) {
  const numeric = Number(value || 0)
  if (numeric <= 1) return Math.max(0, Math.min(100, Math.round(numeric * 100)))
  return Math.max(0, Math.min(100, Math.round(numeric)))
}

function formatNumber(value) {
  return Number(value || 0).toFixed(2).replace(/\.00$/, '')
}

function splitReason(reason) {
  if (!reason) return []
  return String(reason)
    .split(';')
    .map((item) => item.trim())
    .filter(Boolean)
}

function GapComparisonBar({ summary }) {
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

function SkillTable({ title, items, onSelectSkill }) {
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

const STATUS_COLORS = {
  known: '#22c55e',
  inferred: '#38bdf8',
  next_step: '#facc15',
  missing: '#ef4444',
  prerequisite: '#f97316',
  context: '#94a3b8',
}

const STATUS_LABELS = {
  known: 'Known skill',
  inferred: 'Inferred prerequisite',
  next_step: 'Next step',
  missing: 'Missing skill',
  prerequisite: 'Prerequisite',
  context: 'Context node',
}

function CircularMatch({ value, label, accent = 'var(--accent-2)' }) {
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

function RoleCard({ role, featured = false }) {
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

function GraphLegend() {
  return (
    <div className="graph-legend-grid">
      {Object.entries(STATUS_COLORS).map(([status, color]) => (
        <div className="legend-item" key={status}>
          <span className="legend-dot" style={{ background: color }} />
          <span>{STATUS_LABELS[status] || status}</span>
        </div>
      ))}
      <div className="legend-item wide">
        <span>Click any node to inspect evidence, gap scores &amp; resources</span>
      </div>
    </div>
  )
}

function RoadmapGraph({ graph }) {
  const nodes = graph?.nodes || []
  const edges = graph?.edges || []
  if (!nodes.length) {
    return <div className="chip muted">No graph data available.</div>
  }

  const centerX = 50
  const centerY = 50
  const radius = 34
  const nodeMap = new Map(
    nodes.map((node, index) => {
      const angle = (2 * Math.PI * index) / Math.max(nodes.length, 1)
      return [
        node.id,
        {
          ...node,
          x: centerX + radius * Math.cos(angle),
          y: centerY + radius * Math.sin(angle),
        },
      ]
    }),
  )

  return (
    <div className="roadmap-graph-wrap">
      <svg className="roadmap-graph" viewBox="0 0 100 100" role="img" aria-label={graph.title}>
        {edges.map((edge, index) => {
          const source = nodeMap.get(edge.source)
          const target = nodeMap.get(edge.target)
          if (!source || !target) return null
          return (
            <line
              key={`edge-${index}`}
              x1={source.x}
              y1={source.y}
              x2={target.x}
              y2={target.y}
              stroke="rgba(206, 210, 255, 0.42)"
              strokeWidth="0.7"
            />
          )
        })}
        {Array.from(nodeMap.values()).map((node) => (
          <g key={node.id}>
            <circle
              cx={node.x}
              cy={node.y}
              r={Math.max(2.5, Math.min(5.4, (node.size || 18) / 6))}
              fill={STATUS_COLORS[node.status] || '#94a3b8'}
              stroke="#0f1025"
              strokeWidth="0.3"
            />
            <text x={node.x} y={node.y - 4.2} textAnchor="middle" className="graph-node-label">
              {node.label}
            </text>
          </g>
        ))}
      </svg>
      <div className="roadmap-meta-row">
        <span className="chip">Nodes: {graph.meta?.node_count ?? nodes.length}</span>
        <span className="chip">Edges: {graph.meta?.edge_count ?? edges.length}</span>
      </div>
      <GraphLegend />
    </div>
  )
}

function AICareerAdvisorCard({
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

function ReasoningTracePanel({ reasoningTrace }) {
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

        {roadmapReasoning.length > 0 && (
          <div>
            <strong style={{ display: 'block', marginBottom: '0.45rem' }}>Roadmap Reasoning</strong>
            <div className="roadmap-list">
              {roadmapReasoning.map((entry, idx) => (
                <article className="roadmap-item" key={`rm-reason-${entry.skill || idx}`}>
                  <div className="roadmap-item-top">
                    <strong>{entry.heading || entry.skill}</strong>
                    {entry.phase && <span className="chip subtle phase-pill">{entry.phase}</span>}
                  </div>
                  <ul className="reason-list compact">
                    {(entry.reasoningTrace || []).map((line, lineIdx) => (
                      <li key={`rm-${idx}-${lineIdx}`}>{line}</li>
                    ))}
                  </ul>
                </article>
              ))}
            </div>
          </div>
        )}

        {contrastReasoning.length > 0 && (
          <div>
            <strong style={{ display: 'block', marginBottom: '0.45rem' }}>
              Deferred / Contrast Reasoning
            </strong>
            <div className="roadmap-list">
              {contrastReasoning.map((entry, idx) => (
                <article className="roadmap-item" key={`contrast-${entry.skill || idx}`}>
                  <div className="roadmap-item-top">
                    <strong>{entry.heading || entry.skill}</strong>
                  </div>
                  <ul className="reason-list compact">
                    {(entry.reasoningTrace || []).map((line, lineIdx) => (
                      <li key={`contrast-${idx}-${lineIdx}`}>{line}</li>
                    ))}
                  </ul>
                </article>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

function ResultsDashboard({
  data,
  analysisKey,
  initialHoursPerWeek,
  initialTargetWeeks,
  onRecalculate,
  isLoading = false,
  isDemoMode = false,
}) {
  const { overview, skills, insights } = data
  const topRoles = insights.recommendedRoles || []
  const isResumeOnly = overview?.analysisMode === 'resume_only'
  const inferPrerequisites = overview?.inferPrerequisites !== false
  const hasGapSkills = (skills?.hard?.length || 0) > 0 || (skills?.soft?.length || 0) > 0
  const hasCriticalGaps = (insights?.criticalGaps?.length || 0) > 0

  const idPart =
    analysisKey ||
    data?.analysisId ||
    data?.id ||
    [data?.fileName || 'profile', overview?.bestFitRole || 'role', overview?.targetRole || 'none']
      .join('::')
  const storageKey = `skillforge_progress_${idPart}`

  const professionTracks = useMemo(() => (insights?.professionRoadmaps || []).slice(0, 3), [insights])
  const jdGraph = insights?.jdRoadmapGraph || insights?.roadmapGraph
  const hasJdGraph = Boolean(jdGraph?.nodes?.length || insights?.roadmap?.length)
  const targetRoleLabel = overview?.targetRole
  const jdRoadmapList = insights?.roadmap

  const tracks = useMemo(() => {
    const list = []
    if (!isResumeOnly || hasJdGraph) {
      list.push({
        id: 'jd',
        label: targetRoleLabel && targetRoleLabel !== 'N/A' ? `Target JD: ${targetRoleLabel}` : 'Target JD Roadmap',
        roadmap: jdRoadmapList || [],
        graph: jdGraph || { nodes: [], edges: [] },
      })
    }
    professionTracks.forEach((pt, idx) => {
      list.push({
        id: `prof-${idx}`,
        label: pt.role || `Role ${idx + 1}`,
        roadmap: pt.roadmap || [],
        graph: pt.graph || { nodes: [], edges: [] },
      })
    })
    return list
  }, [isResumeOnly, hasJdGraph, targetRoleLabel, jdRoadmapList, jdGraph, professionTracks])

  const [activeTrackId, setActiveTrackId] = useState(tracks[0]?.id || 'jd')
  const activeTrack = useMemo(
    () =>
      tracks.find((t) => t.id === activeTrackId) ||
      tracks[0] || {
        id: 'jd',
        label: 'Roadmap',
        roadmap: jdRoadmapList || [],
        graph: jdGraph || { nodes: [], edges: [] },
      },
    [tracks, activeTrackId, jdRoadmapList, jdGraph],
  )

  const [budgetHours, setBudgetHours] = useState(40)
  const [completedSkills, setCompletedSkills] = useState(
    () => loadSavedProgress(storageKey).completedSkills,
  )
  const [completedProjectIds, setCompletedProjectIds] = useState(
    () => loadSavedProgress(storageKey).completedProjectIds,
  )
  const [checkedChecklistIds, setCheckedChecklistIds] = useState(
    () => loadSavedProgress(storageKey).checkedChecklistIds,
  )
  const [reoptimized, setReoptimized] = useState(null)
  const [reoptError, setReoptError] = useState('')
  const [selectedSkill, setSelectedSkill] = useState(null)

  useEffect(() => {
    try {
      window.localStorage.setItem(
        storageKey,
        JSON.stringify({
          completedSkills,
          completedProjectIds,
          checkedChecklistIds,
        }),
      )
    } catch {
      // Ignore storage quota errors
    }
  }, [storageKey, completedSkills, completedProjectIds, checkedChecklistIds])

  const activeRoadmapItems = useMemo(() => activeTrack.roadmap || [], [activeTrack])
  const activeEdges = useMemo(() => activeTrack.graph?.edges || [], [activeTrack])

  useEffect(() => {
    if (!activeRoadmapItems.length) {
      return
    }
    const payload = {
      roadmapItems: activeRoadmapItems,
      edges: activeEdges,
      budgetHours,
      completedSkills,
      excludedPrerequisites: overview?.excludedPrerequisites || [],
    }
    if (isDemoMode) {
      const timer = setTimeout(() => {
        setReoptimized(reoptimizeClientSide(payload))
        setReoptError('')
      }, 120)
      return () => clearTimeout(timer)
    }
    const controller = new AbortController()
    const timer = setTimeout(() => {
      fetch(`${API_BASE_URL}/reoptimize`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        signal: controller.signal,
        body: JSON.stringify(payload),
      })
        .then((res) => (res.ok ? res.json() : Promise.reject(new Error(`HTTP ${res.status}`))))
        .then((json) => {
          setReoptimized(json)
          setReoptError('')
        })
        .catch((err) => {
          if (err?.name !== 'AbortError') {
            setReoptimized(reoptimizeClientSide(payload))
            setReoptError('')
          }
        })
    }, 200)

    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [activeRoadmapItems, activeEdges, budgetHours, completedSkills, overview?.excludedPrerequisites, isDemoMode])

  const displayedRoadmap = reoptimized?.selectedRoadmap || activeRoadmapItems
  const deferredSet = useMemo(
    () => new Set((reoptimized?.deferredSkills || []).map((d) => String(d.skill || '').trim().toLowerCase())),
    [reoptimized],
  )
  const roadmapBySkill = useMemo(() => {
    const map = {}
    displayedRoadmap.forEach((item) => {
      const key = String(item.skill || '').trim().toLowerCase()
      if (key) map[key] = item
    })
    return map
  }, [displayedRoadmap])

  const toggleKnownSkill = (skillName) => {
    const norm = String(skillName || '').trim().toLowerCase()
    if (!norm) return
    setCompletedSkills((prev) =>
      prev.includes(norm) ? prev.filter((item) => item !== norm) : [...prev, norm],
    )
  }

  const toggleProject = (projectId) => {
    const id = String(projectId || '')
    if (!id) return
    setCompletedProjectIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id],
    )
  }

  const toggleChecklistItem = (itemId) => {
    const id = String(itemId || '')
    if (!id) return
    setCheckedChecklistIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id],
    )
  }

  const handleResetProgress = () => {
    setCompletedSkills([])
    setCompletedProjectIds([])
    setCheckedChecklistIds([])
    try {
      window.localStorage.removeItem(storageKey)
    } catch {
      // Ignore storage errors
    }
  }

  const projectsList = useMemo(
    () => (Array.isArray(insights?.projectRecommendations) ? insights.projectRecommendations : []),
    [insights],
  )

  const progressMetrics = useMemo(() => {
    const uniqueSkillMap = new Map()
    activeRoadmapItems.forEach((item) => {
      const norm = String(item.skill || '').trim().toLowerCase()
      if (norm && !uniqueSkillMap.has(norm)) {
        uniqueSkillMap.set(norm, Number(item.estimatedHours || 0))
      }
    })

    let completedSkillCount = 0
    let completedHours = 0
    let totalHours = 0

    uniqueSkillMap.forEach((hours, norm) => {
      totalHours += hours
      if (completedSkills.includes(norm)) {
        completedSkillCount += 1
        completedHours += hours
      }
    })

    let completedProjectCount = 0
    projectsList.forEach((project, idx) => {
      const pid = String(project?.id || project?.title || project?.name || `project-${idx}`)
      const pHours = Number(project?.estimatedHours ?? project?.estimated_hours ?? 0)
      totalHours += pHours
      if (completedProjectIds.includes(pid)) {
        completedProjectCount += 1
        completedHours += pHours
      }
    })

    return {
      completedSkillsCount: completedSkillCount,
      totalSkillsCount: uniqueSkillMap.size,
      completedProjectsCount: completedProjectCount,
      totalProjectsCount: projectsList.length,
      completedHours: Math.round(completedHours),
      remainingHours: Math.max(0, Math.round(totalHours - completedHours)),
    }
  }, [activeRoadmapItems, completedSkills, projectsList, completedProjectIds])

  const findSkillContext = (skillName) => {
    const norm = String(skillName || '').trim().toLowerCase()
    const allGaps = [...(skills?.hard || []), ...(skills?.soft || [])]
    const allResume = [...(skills?.resumeHard || []), ...(skills?.resumeSoft || [])]
    const gapEntry = allGaps.find((g) => String(g.name || '').trim().toLowerCase() === norm) || null
    const resumeEntry = allResume.find((r) => String(r.name || '').trim().toLowerCase() === norm) || null
    const roadmapEntry =
      displayedRoadmap.find((r) => String(r.skill || '').trim().toLowerCase() === norm) ||
      activeRoadmapItems.find((r) => String(r.skill || '').trim().toLowerCase() === norm) ||
      null
    const trace = data.reasoningTrace || {}
    const reasoningEntries = [
      ...(trace.gapReasoning || []),
      ...(trace.roadmapReasoning || []),
    ]
      .filter((entry) => String(entry.skill || '').trim().toLowerCase() === norm)
      .flatMap((entry) => entry.reasoningTrace || [])
    return { gapEntry, resumeEntry, roadmapEntry, reasoningEntries, isKnown: completedSkills.includes(norm) }
  }

  const hasRoadmapGraph = (activeTrack.graph?.nodes?.length || 0) > 0
  const drawerCtx = selectedSkill ? findSkillContext(selectedSkill) : null

  return (
    <section className="results">
      <p className="panel-caption" style={{ margin: '0 0 0.25rem' }}>
        Estimated proficiency &amp; fit scores — intended as career guidance, not guaranteed probabilities.
      </p>
      <ProgressTrackerBar
        completedSkillsCount={progressMetrics.completedSkillsCount}
        totalSkillsCount={progressMetrics.totalSkillsCount}
        completedProjectsCount={progressMetrics.completedProjectsCount}
        totalProjectsCount={progressMetrics.totalProjectsCount}
        completedHours={progressMetrics.completedHours}
        remainingHours={progressMetrics.remainingHours}
        onResetProgress={handleResetProgress}
      />
      <AICareerAdvisorCard
        key={`${data.fileName}-${inferPrerequisites}-${(overview?.excludedPrerequisites || []).join(',')}`}
        advisorData={data.aiAdvisorSummary}
        verifiedPrerequisites={data.verifiedPrerequisites}
        inferPrerequisites={inferPrerequisites}
        onRecalculate={onRecalculate}
        isLoading={isLoading}
      />

      {!isResumeOnly && <GapComparisonBar summary={overview.gapComparison} />}

      <div className="hero-metrics">
        <div className="metric-card hero-card">
          <div>
            <span className="eyebrow">{isResumeOnly ? 'Career discovery' : 'Best-fit role'}</span>
            <h2>{overview.bestFitRole}</h2>
            <p className="metric-support">
              {isResumeOnly
                ? 'Top career match discovered from your resume profile.'
                : 'Top recommendation from profession mapping.'}
            </p>
          </div>
          <CircularMatch value={overview.bestFitScore} label="match" />
        </div>
        <div className="metric-card">
          <h4>Next Steps</h4>
          <div className="chips next-steps-chips">
            {(overview.nextSteps || []).slice(0, 4).map((step) => (
              <span className="chip" key={step}>
                {step}
              </span>
            ))}
          </div>
        </div>
      </div>

      <div className="panel">
        <div className="panel-heading">
          <div>
            <span className="eyebrow">Top 3 results</span>
            <h3>Best-Fit Roles</h3>
          </div>
        </div>
        <div className="role-grid">
          {topRoles.map((role, index) => (
            <RoleCard key={role.role} role={role} featured={index === 0} />
          ))}
        </div>
      </div>

      <div className="results-grid">
        {(!isResumeOnly || hasGapSkills) && (
          <SkillTable title="Hard Skill Gaps" items={skills.hard} onSelectSkill={setSelectedSkill} />
        )}
        {(!isResumeOnly || hasGapSkills) && (
          <SkillTable title="Soft Skill Gaps" items={skills.soft} onSelectSkill={setSelectedSkill} />
        )}
        <SkillTable title="Resume Hard Skills" items={skills.resumeHard} onSelectSkill={setSelectedSkill} />
        <SkillTable title="Resume Soft Skills" items={skills.resumeSoft} onSelectSkill={setSelectedSkill} />
      </div>

      {(!isResumeOnly || hasCriticalGaps) && (
        <div className="panel">
          <h3>Critical Gaps</h3>
          <div className="chips">
            {insights.criticalGaps.length === 0 && (
              <span className="chip muted">No critical gaps identified</span>
            )}
            {insights.criticalGaps.map((item) => (
              <span key={`gap-${item.name}`} className="chip warning">
                {item.name} ({item.gapScore})
              </span>
            ))}
          </div>
        </div>
      )}

      <div className="panel">
        <div className="panel-heading">
          <div>
            <span className="eyebrow">Track &amp; Time-Budget Optimizer</span>
            <h3>Roadmap Recommendations</h3>
          </div>
          {reoptimized && (
            <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', alignItems: 'center' }}>
              <span className="chip">
                {reoptimized.usedHours}h / {reoptimized.budgetHours}h used
              </span>
              <span className="chip" style={{ borderColor: 'var(--accent-1)' }}>
                Readiness gain: {Math.round((reoptimized.projectedCoverageGain || 0) * 100)}%
              </span>
              <span className="chip subtle">Solved in {reoptimized.solverMs} ms</span>
            </div>
          )}
        </div>

        {tracks.length > 1 && (
          <div className="track-tabs" role="tablist" aria-label="Roadmap Track Switcher">
            {tracks.map((track) => (
              <button
                key={track.id}
                type="button"
                role="tab"
                aria-selected={activeTrack.id === track.id}
                className={`track-tab ${activeTrack.id === track.id ? 'active' : ''}`}
                onClick={() => setActiveTrackId(track.id)}
              >
                {track.label}
              </button>
            ))}
          </div>
        )}

        <div className="budget-bar">
          <label htmlFor="study-budget-slider" className="budget-label">
            <span>Study Budget: <strong>{budgetHours}h</strong></span>
            <span className="panel-caption">Adjust hours to re-optimize phased roadmap via PCKP solver</span>
          </label>
          <input
            id="study-budget-slider"
            type="range"
            min={10}
            max={120}
            step={2}
            value={budgetHours}
            onChange={(e) => setBudgetHours(Number(e.target.value))}
          />
          {reoptError && <span className="chip muted">{reoptError}</span>}
        </div>

        <div className="roadmap-list">
          {displayedRoadmap.map((item) => {
            const normSkill = String(item.skill || '').trim().toLowerCase()
            const isKnown = completedSkills.includes(normSkill)
            return (
              <article className="roadmap-item" key={`roadmap-${item.skill}`}>
                <div className="roadmap-node-header">
                  <span className="eyebrow">Roadmap node</span>
                  <strong
                    className="roadmap-node-title"
                    onClick={() => setSelectedSkill(item.skill)}
                  >
                    {item.skill}
                  </strong>
                </div>
                <div className="roadmap-item-meta">
                  <label className="chip subtle phase-pill" style={{ cursor: 'pointer', gap: '0.35rem' }}>
                    <input
                      type="checkbox"
                      checked={isKnown}
                      onChange={() => toggleKnownSkill(item.skill)}
                    />
                    <span>Mark as Known</span>
                  </label>
                  {item.phase && <span className="chip subtle phase-pill">{item.phase}</span>}
                  {item.estimatedHours != null && (
                    <span className="chip subtle phase-pill">{item.estimatedHours}h</span>
                  )}
                  <span className="chip subtle phase-pill">Priority {formatNumber(item.priority)}</span>
                </div>
              <ul className="reason-list compact">
                {splitReason(item.reason).map((line) => (
                  <li key={`${item.skill}-${line}`}>{line}</li>
                ))}
              </ul>
              {!!(item.resourceDetails?.length || item.resources?.length) && (
                <div className="resource-row" style={{ flexDirection: 'column', alignItems: 'stretch', gap: '0.45rem' }}>
                  {(item.resourceDetails?.length
                    ? item.resourceDetails
                    : item.resources.map((title) => ({ title }))
                  )
                    .slice(0, 3)
                    .map((res, rIdx) => {
                      const safeUrl = typeof res.url === 'string' && /^https?:\/\//i.test(res.url.trim()) ? res.url.trim() : ''
                      const content = (
                        <div
                          style={{
                            display: 'flex',
                            flexWrap: 'wrap',
                            alignItems: 'center',
                            justifyContent: 'space-between',
                            gap: '0.4rem',
                            padding: '0.45rem 0.7rem',
                            borderRadius: '10px',
                            background: 'rgba(110, 85, 255, 0.12)',
                            border: '1px solid rgba(110, 85, 255, 0.25)',
                            color: 'var(--text)',
                            fontSize: '0.82rem',
                          }}
                        >
                          <span style={{ fontWeight: 600 }}>
                            {res.title}
                            {safeUrl ? ' ↗' : ''}
                          </span>
                          <span style={{ display: 'inline-flex', flexWrap: 'wrap', gap: '0.3rem' }}>
                            {res.platform && <span className="chip subtle">{res.platform}</span>}
                            {res.duration && <span className="chip subtle">{res.duration}</span>}
                            {res.level && <span className="chip subtle">{res.level}</span>}
                            {typeof res.free === 'boolean' && (
                              <span
                                className="chip subtle"
                                style={{
                                  color: res.free ? 'var(--success)' : 'var(--gold)',
                                }}
                              >
                                {res.free ? 'Free' : 'Paid'}
                              </span>
                            )}
                          </span>
                        </div>
                      )
                      return safeUrl ? (
                        <a
                          key={`${item.skill}-${res.title}-${rIdx}`}
                          href={safeUrl}
                          target="_blank"
                          rel="noopener noreferrer"
                          style={{ textDecoration: 'none' }}
                        >
                          {content}
                        </a>
                      ) : (
                        <div key={`${item.skill}-${res.title}-${rIdx}`}>{content}</div>
                      )
                    })}
                </div>
              )}
            </article>
            )
          })}
        </div>
        {reoptimized?.deferredSkills?.length > 0 && (
          <div style={{ marginTop: '0.9rem' }}>
            <span className="eyebrow">Deferred outside {budgetHours}h budget</span>
            <div className="chips" style={{ marginTop: '0.35rem' }}>
              {reoptimized.deferredSkills.map((def) => (
                <span key={`def-${def.skill}`} className="chip muted">
                  {def.skill} ({def.estimated_hours}h)
                </span>
              ))}
            </div>
          </div>
        )}
      </div>

      {(!isResumeOnly || hasRoadmapGraph) && (
        <div className="panel">
          <div className="panel-heading">
            <div>
              <span className="eyebrow">Interactive Layered DAG</span>
              <h3>{activeTrack.label}</h3>
            </div>
            <p className="panel-caption">Left-to-right Phase 1 → Phase N dependency graph. Click any node to inspect.</p>
          </div>
          <RoadmapDag
            graph={activeTrack.graph}
            roadmapBySkill={roadmapBySkill}
            completedSkills={completedSkills}
            deferredSkillSet={deferredSet}
            onSelectSkill={setSelectedSkill}
          />
          <GraphLegend />
        </div>
      )}

      <WeeklyTimelineTable
        weeklyTimeline={insights?.weeklyTimeline}
        roadmapItems={displayedRoadmap}
        budgetHours={budgetHours}
        initialHoursPerWeek={initialHoursPerWeek ?? overview?.hoursPerWeek ?? 10}
        initialTargetWeeks={initialTargetWeeks ?? overview?.targetWeeks ?? 12}
      />

      <ProjectRecommendations
        projects={projectsList}
        completedProjectIds={completedProjectIds}
        onToggleProject={toggleProject}
      />

      <InterviewPrepPanel
        interviewPrep={insights?.interviewPrep}
        checkedChecklistIds={checkedChecklistIds}
        onToggleChecklistItem={toggleChecklistItem}
      />

      <ReasoningTracePanel reasoningTrace={data.reasoningTrace} />
      {selectedSkill && drawerCtx && (
        <SkillInspectorDrawer
          skillName={selectedSkill}
          gapEntry={drawerCtx.gapEntry}
          resumeEntry={drawerCtx.resumeEntry}
          roadmapEntry={drawerCtx.roadmapEntry}
          reasoningEntries={drawerCtx.reasoningEntries}
          isKnown={drawerCtx.isKnown}
          onToggleKnown={toggleKnownSkill}
          onClose={() => setSelectedSkill(null)}
        />
      )}
    </section>
  )
}

export default ResultsDashboard

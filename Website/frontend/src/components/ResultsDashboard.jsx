import { useEffect, useMemo, useState } from 'react'
import AICareerAdvisorCard from './AICareerAdvisorCard'
import InterviewPrepPanel from './InterviewPrepPanel'
import ProgressTrackerBar from './ProgressTrackerBar'
import ProjectRecommendations from './ProjectRecommendations'
import ReasoningTracePanel from './ReasoningTracePanel'
import RoadmapDag from './RoadmapDag'
import { CircularMatch, GapComparisonBar, RoleCard } from './RoleMatchSection'
import SkillInspectorDrawer from './SkillInspectorDrawer'
import SkillTable from './SkillTable'
import WeeklyTimelineTable from './WeeklyTimelineTable'
import { apiClient } from '../utils/apiClient'
import { reoptimizeClientSide } from '../utils/clientReoptimizer'
import { formatNumber, getAnalysisKey, splitReason } from '../utils/formatting'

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

  const idPart = analysisKey || getAnalysisKey(data)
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

  const hpw = initialHoursPerWeek ?? overview?.hoursPerWeek
  const tw = initialTargetWeeks ?? overview?.targetWeeks
  const initialBudgetHours =
    hpw != null && tw != null
      ? Math.max(10, Math.min(120, Math.round(Number(hpw) * Number(tw))))
      : 40

  const [budgetHours, setBudgetHours] = useState(initialBudgetHours)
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
      apiClient
        .reoptimizeRoadmap(payload, { signal: controller.signal })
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
                        const safeUrl =
                          typeof res.url === 'string' && /^https?:\/\//i.test(res.url.trim()) ? res.url.trim() : ''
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
        isDynamicTimeline={
          Boolean(reoptimized) ||
          completedSkills.length > 0 ||
          budgetHours !== initialBudgetHours
        }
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

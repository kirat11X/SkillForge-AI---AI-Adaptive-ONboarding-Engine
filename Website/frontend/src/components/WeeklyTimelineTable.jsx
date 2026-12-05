import { useMemo, useState } from 'react'

function clamp(val, min, max) {
  return Math.max(min, Math.min(max, Number(val) || min))
}

function WeeklyTimelineTable({
  weeklyTimeline,
  roadmapItems = [],
  budgetHours = 40,
  isDynamicTimeline = false,
  initialHoursPerWeek = 10,
  initialTargetWeeks = 12,
}) {
  const [hoursPerWeek, setHoursPerWeek] = useState(() => clamp(initialHoursPerWeek, 5, 25))
  const [targetWeeks, setTargetWeeks] = useState(() => clamp(initialTargetWeeks, 4, 24))
  const useServerTimeline =
    !isDynamicTimeline &&
    Array.isArray(weeklyTimeline) &&
    weeklyTimeline.length > 0 &&
    hoursPerWeek === clamp(initialHoursPerWeek, 5, 25) &&
    targetWeeks === clamp(initialTargetWeeks, 4, 24)

  const sourceItems = useMemo(() => {
    if (!isDynamicTimeline && Array.isArray(weeklyTimeline) && weeklyTimeline.length > 0) {
      return weeklyTimeline
    }
    return (roadmapItems || []).map((item) => ({
      phase: item.phase,
      focusSkills: item.skill ? [item.skill] : [],
      learningFocus: item.skill,
      suggestedActivity:
        item.resourceDetails?.[0]?.title ||
        item.resources?.[0] ||
        `Study ${item.skill} fundamentals and complete guided practice`,
      milestone: `${item.phase || 'Core'} proficiency in ${item.skill}`,
      estimatedHours: item.estimatedHours ?? 8,
    }))
  }, [isDynamicTimeline, weeklyTimeline, roadmapItems])

  const computedRows = useMemo(() => {
    if (!sourceItems.length) return []
    const defaultItemHours = Math.max(4, Math.round(budgetHours / sourceItems.length))
    let cumulativeHours = 0

    return sourceItems.map((entry, idx) => {
      const hours = Math.max(1, Number(entry.estimatedHours ?? entry.hours ?? defaultItemHours))
      const startWeek = Math.floor(cumulativeHours / hoursPerWeek) + 1
      cumulativeHours += hours
      const endWeek = Math.max(startWeek, Math.ceil(cumulativeHours / hoursPerWeek))
      const computedLabel =
        startWeek === endWeek ? `Week ${startWeek}` : `Week ${startWeek}–${endWeek}`
      const timelineLabel = useServerTimeline && entry.weekRange ? entry.weekRange : computedLabel
      const exceedsTarget = endWeek > targetWeeks
      const focusSkills = Array.isArray(entry.focusSkills) ? entry.focusSkills : []
      const focusTitle =
        entry.learningFocus ||
        entry.focus ||
        (focusSkills.length > 0 ? focusSkills.join(', ') : null) ||
        entry.skill ||
        entry.phase ||
        `Phase ${idx + 1}`

      return {
        id: `${focusTitle}-${idx}`,
        timelineLabel,
        exceedsTarget,
        hours,
        phase: entry.phase || null,
        focusSkills,
        focus: focusTitle,
        activity:
          entry.suggestedActivity ||
          entry.activity ||
          'Complete structured exercises and hands-on practice',
        milestone: entry.milestone || 'Verify competency with a mini-deliverable',
      }
    })
  }, [sourceItems, hoursPerWeek, targetWeeks, budgetHours, useServerTimeline])

  if (!computedRows.length) {
    return null
  }

  const totalCapacityHours = hoursPerWeek * targetWeeks

  return (
    <div className="panel timeline-panel">
      <div className="panel-heading">
        <div>
          <span className="eyebrow">Week-by-week schedule</span>
          <h3>Personalised Learning Timeline</h3>
        </div>
        <div className="timeline-summary-chips">
          <span className="chip">
            Capacity: {totalCapacityHours}h ({hoursPerWeek}h/wk × {targetWeeks} wks)
          </span>
          <span className="chip subtle">Study Budget: {budgetHours}h</span>
        </div>
      </div>

      <div className="timeline-controls">
        <label className="timeline-control-item" htmlFor="timeline-hours-per-week">
          <span>
            Hours / Week: <strong>{hoursPerWeek}h</strong>
          </span>
          <input
            id="timeline-hours-per-week"
            type="range"
            min={5}
            max={25}
            step={1}
            value={hoursPerWeek}
            onChange={(e) => setHoursPerWeek(clamp(e.target.value, 5, 25))}
          />
        </label>

        <label className="timeline-control-item" htmlFor="timeline-target-weeks">
          <span>
            Target Weeks: <strong>{targetWeeks} wks</strong>
          </span>
          <input
            id="timeline-target-weeks"
            type="range"
            min={4}
            max={24}
            step={1}
            value={targetWeeks}
            onChange={(e) => setTargetWeeks(clamp(e.target.value, 4, 24))}
          />
        </label>
      </div>

      <div className="timeline-table-wrap">
        <table className="timeline-table">
          <thead>
            <tr>
              <th>Timeline</th>
              <th>Learning Focus</th>
              <th>Suggested Activity</th>
              <th>Milestone</th>
            </tr>
          </thead>
          <tbody>
            {computedRows.map((row) => (
              <tr key={row.id} className={row.exceedsTarget ? 'timeline-row-overflow' : ''}>
                <td className="timeline-cell-week">
                  <span className="chip timeline-week-chip">{row.timelineLabel}</span>
                  <span className="timeline-hours-note">{row.hours}h</span>
                  {row.exceedsTarget && (
                    <span className="chip warning timeline-overflow-chip">
                      Beyond {targetWeeks}w
                    </span>
                  )}
                </td>
                <td>
                  {row.phase && row.phase !== row.focus && (
                    <div className="panel-caption" style={{ fontSize: '0.75rem', marginBottom: '0.2rem' }}>
                      {row.phase}
                    </div>
                  )}
                  <strong>{row.focus}</strong>
                  {row.focusSkills.length > 0 && row.focus === row.focusSkills.join(', ') ? null : (
                    row.focusSkills.length > 0 && (
                      <div className="chips" style={{ marginTop: '0.35rem' }}>
                        {row.focusSkills.map((sk) => (
                          <span key={`${row.id}-${sk}`} className="chip subtle">
                            {sk}
                          </span>
                        ))}
                      </div>
                    )
                  )}
                </td>
                <td>{row.activity}</td>
                <td>{row.milestone}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

export default WeeklyTimelineTable

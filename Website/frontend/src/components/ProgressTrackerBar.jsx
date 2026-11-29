function ProgressTrackerBar({
  completedSkillsCount = 0,
  totalSkillsCount = 0,
  completedProjectsCount = 0,
  totalProjectsCount = 0,
  completedHours = 0,
  remainingHours = 0,
  onResetProgress,
}) {
  const totalItems = totalSkillsCount + totalProjectsCount
  const doneItems = completedSkillsCount + completedProjectsCount
  const readinessPercent =
    totalItems > 0 ? Math.min(100, Math.round((doneItems / totalItems) * 100)) : 0
  const hasAnyProgress = doneItems > 0

  return (
    <div className="panel progress-tracker-bar" role="region" aria-label="Learning Progress Tracker">
      <div className="progress-tracker-top">
        <div className="progress-tracker-title">
          <div className="progress-headline">
            <h3>Overall Readiness Progress</h3>
            <span className="progress-percent-badge">{readinessPercent}%</span>
          </div>
        </div>
        <button
          type="button"
          className="secondary-btn reset-progress-btn"
          onClick={onResetProgress}
          disabled={!hasAnyProgress}
        >
          Reset Progress
        </button>
      </div>

      <div
        className="progress-bar-track"
        role="progressbar"
        aria-valuenow={readinessPercent}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label="Overall readiness progress"
      >
        <div className="progress-bar-fill" style={{ width: `${readinessPercent}%` }} />
      </div>

      <div className="progress-metrics-grid">
        <div className="progress-stat">
          <span className="progress-stat-label">Completed Skills</span>
          <strong className="progress-stat-value">
            {completedSkillsCount} / {totalSkillsCount}
          </strong>
        </div>
        <div className="progress-stat">
          <span className="progress-stat-label">Portfolio Projects</span>
          <strong className="progress-stat-value">
            {completedProjectsCount} / {totalProjectsCount}
          </strong>
        </div>
        <div className="progress-stat">
          <span className="progress-stat-label">Hours Completed</span>
          <strong className="progress-stat-value">{completedHours}h</strong>
        </div>
        <div className="progress-stat">
          <span className="progress-stat-label">Hours Remaining</span>
          <strong className="progress-stat-value">{remainingHours}h</strong>
        </div>
      </div>
    </div>
  )
}

export default ProgressTrackerBar

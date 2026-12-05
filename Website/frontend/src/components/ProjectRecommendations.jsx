import { difficultyClass } from '../utils/formatting'

function getProjectKey(project, index) {
  return String(project?.id || project?.title || project?.name || `project-${index}`)
}

function ProjectRecommendations({
  projects = [],
  completedProjectIds = [],
  onToggleProject,
}) {
  if (!Array.isArray(projects) || projects.length === 0) {
    return null
  }

  return (
    <div className="panel projects-panel">
      <div className="panel-heading">
        <div>
          <span className="eyebrow">Hands-on portfolio builder</span>
          <h3>Practical Portfolio Projects</h3>
        </div>
        <p className="panel-caption">
          Build targeted projects to close skill gaps and demonstrate readiness to recruiters.
        </p>
      </div>

      <div className="projects-grid">
        {projects.map((project, idx) => {
          const projectId = getProjectKey(project, idx)
          const isCompleted = completedProjectIds.includes(projectId)
          const title = project.title || project.name || `Portfolio Project ${idx + 1}`
          const summary = project.summary || project.description
          const difficulty = project.difficulty || 'Intermediate'
          const hours = project.estimatedHours ?? project.estimated_hours
          const targetSkills =
            project.matchedGapSkills ||
            project.targetSkills ||
            project.skillsPracticed ||
            project.skills ||
            []
          const deliverables = project.deliverables || []

          return (
            <article
              key={projectId}
              className={`project-card ${isCompleted ? 'completed' : ''}`}
            >
              <div className="project-card-header">
                <div>
                  <h4>{title}</h4>
                  {summary && <p className="project-description">{summary}</p>}
                </div>
                <div className="project-badges">
                  <span className={`chip subtle ${difficultyClass(difficulty)}`}>
                    {difficulty}
                  </span>
                  {hours != null && <span className="chip subtle">{hours}h</span>}
                </div>
              </div>

              {targetSkills.length > 0 && (
                <div className="project-skills-section">
                  <span className="project-sublabel">Target Skills Practiced</span>
                  <div className="chips">
                    {targetSkills.map((skill) => (
                      <span key={`${projectId}-${skill}`} className="chip subtle">
                        {skill}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {deliverables.length > 0 && (
                <div className="project-deliverables-section">
                  <span className="project-sublabel">Deliverables</span>
                  <ul className="project-deliverables-list">
                    {deliverables.map((item, dIdx) => (
                      <li key={`${projectId}-deliv-${dIdx}`}>{item}</li>
                    ))}
                  </ul>
                </div>
              )}

              {project.portfolioImpact && (
                <p className="panel-caption" style={{ margin: '0.25rem 0 0.5rem' }}>
                  <strong>Portfolio Impact:</strong> {project.portfolioImpact}
                </p>
              )}

              <label className="project-complete-toggle">
                <input
                  type="checkbox"
                  checked={isCompleted}
                  onChange={() => onToggleProject && onToggleProject(projectId)}
                />
                <span>{isCompleted ? 'Project Completed ✓' : 'Mark Project Completed'}</span>
              </label>
            </article>
          )
        })}
      </div>
    </div>
  )
}

export default ProjectRecommendations

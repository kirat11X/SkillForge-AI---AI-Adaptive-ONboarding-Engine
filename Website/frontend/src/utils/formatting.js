export function formatNumber(value) {
  return Number(value || 0).toFixed(2).replace(/\.00$/, '')
}

export function scoreToPercent(value) {
  const numeric = Number(value || 0)
  if (numeric <= 1) return Math.max(0, Math.min(100, Math.round(numeric * 100)))
  return Math.max(0, Math.min(100, Math.round(numeric)))
}

export function splitReason(reason) {
  if (!reason) return []
  return String(reason)
    .split(';')
    .map((item) => item.trim())
    .filter(Boolean)
}

export function difficultyClass(difficulty) {
  const norm = String(difficulty || '').toLowerCase()
  if (norm.includes('beginner') || norm.includes('easy')) return 'difficulty-beginner'
  if (norm.includes('advanced') || norm.includes('hard')) return 'difficulty-advanced'
  return 'difficulty-intermediate'
}

export function getAnalysisKey(data) {
  if (!data) return 'none'
  const raw =
    data.analysisId ||
    data.id ||
    [
      data.fileName || 'profile',
      data.overview?.bestFitRole || 'role',
      data.overview?.targetRole || 'none',
    ].join('::')
  return String(raw)
}

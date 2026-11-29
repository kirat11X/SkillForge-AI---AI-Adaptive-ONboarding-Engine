/**
 * Deterministic client-side precedence-aware knapsack fallback for static Vercel Demo Mode
 * or when POST /reoptimize is unreachable.
 */

function normSkill(value) {
  return String(value || '')
    .trim()
    .toLowerCase()
    .replace(/\s+/g, ' ')
}

function estimateHours(item) {
  const explicit = Number(item.estimatedHours ?? item.estimated_hours ?? item.hours ?? 0)
  if (explicit > 0) return Math.round(explicit * 100) / 100
  const difficulty = Number(item.difficulty ?? 0)
  if (difficulty > 0) return Math.min(15, Math.max(6, Math.round((6 + difficulty * 0.9) * 10) / 10))
  return 8
}

function itemValue(item) {
  const val = Number(item.value ?? 0)
  if (val > 0) return val
  const priority = Number(item.priority ?? 1)
  return Math.max(0.5, priority)
}

export function reoptimizeClientSide({
  roadmapItems = [],
  edges = [],
  budgetHours = 40,
  completedSkills = [],
  excludedPrerequisites = [],
}) {
  const t0 = typeof performance !== 'undefined' ? performance.now() : Date.now()
  const budget = Math.max(0, Number(budgetHours || 0))
  const completedSet = new Set((completedSkills || []).map(normSkill).filter(Boolean))
  const excludedSet = new Set((excludedPrerequisites || []).map(normSkill).filter(Boolean))

  const activeByKey = new Map()
  for (const raw of roadmapItems || []) {
    const key = normSkill(raw?.skill)
    if (!key || completedSet.has(key) || excludedSet.has(key) || activeByKey.has(key)) continue
    activeByKey.set(key, {
      ...raw,
      _key: key,
      estimatedHours: estimateHours(raw),
      value: Math.round(itemValue(raw) * 100) / 100,
    })
  }

  if (activeByKey.size === 0 || budget <= 0) {
    const deferredSkills = Array.from(activeByKey.values()).map((it) => ({
      skill: it.skill,
      estimated_hours: it.estimatedHours,
      value: it.value,
    }))
    return {
      status: 'ok',
      selectedRoadmap: [],
      usedHours: 0,
      budgetHours: Math.round(budget * 100) / 100,
      projectedCoverageGain: 0,
      updatedReadinessEstimate: 0,
      deferredSkills,
      solverMs: 0.5,
      offlineClientFallback: true,
    }
  }

  // Build prerequisite adjacency among active nodes
  const prereqsOf = new Map()
  const dependentsOf = new Map()
  for (const key of activeByKey.keys()) {
    prereqsOf.set(key, new Set())
    dependentsOf.set(key, new Set())
  }
  const blocked = new Set()
  for (const edge of edges || []) {
    const u = normSkill(edge?.source || edge?.from)
    const v = normSkill(edge?.target || edge?.to)
    if (!u || !v || u === v || !activeByKey.has(v)) continue
    if (completedSet.has(u)) continue
    if (excludedSet.has(u)) {
      blocked.add(v)
      continue
    }
    if (activeByKey.has(u)) {
      prereqsOf.get(v).add(u)
      dependentsOf.get(u).add(v)
    }
  }

  const collectChain = (targetKey, selectedSet) => {
    const chain = []
    const visiting = new Set()
    const dfs = (k) => {
      if (selectedSet.has(k) || visiting.has(k) || !activeByKey.has(k)) return true
      if (blocked.has(k)) return false
      visiting.add(k)
      for (const p of prereqsOf.get(k) || []) {
        if (!dfs(p)) return false
      }
      visiting.delete(k)
      if (!chain.includes(k)) chain.push(k)
      return true
    }
    if (!dfs(targetKey)) return null
    return chain
  }

  const candidates = Array.from(activeByKey.values()).sort(
    (a, b) => b.value / Math.max(1, b.estimatedHours) - a.value / Math.max(1, a.estimatedHours),
  )

  const selectedSet = new Set()
  let usedHours = 0
  for (const cand of candidates) {
    if (selectedSet.has(cand._key) || blocked.has(cand._key)) continue
    const chain = collectChain(cand._key, selectedSet)
    if (!chain || chain.length === 0) continue
    const chainHours = chain.reduce((acc, k) => acc + activeByKey.get(k).estimatedHours, 0)
    if (usedHours + chainHours <= budget + 1e-6) {
      for (const k of chain) {
        selectedSet.add(k)
      }
      usedHours += chainHours
    }
  }

  // Assign topological Phase 1..N across selected items
  const inDegree = new Map()
  for (const k of selectedSet) {
    let deg = 0
    for (const p of prereqsOf.get(k) || []) {
      if (selectedSet.has(p)) deg += 1
    }
    inDegree.set(k, deg)
  }

  const phaseMap = new Map()
  let frontier = Array.from(selectedSet).filter((k) => inDegree.get(k) === 0)
  let phaseNum = 1
  const visited = new Set()
  while (frontier.length > 0) {
    const nextFrontier = []
    for (const k of frontier) {
      if (visited.has(k)) continue
      visited.add(k)
      phaseMap.set(k, phaseNum)
      for (const dep of dependentsOf.get(k) || []) {
        if (!selectedSet.has(dep)) continue
        inDegree.set(dep, (inDegree.get(dep) || 1) - 1)
        if (inDegree.get(dep) <= 0) nextFrontier.push(dep)
      }
    }
    frontier = nextFrontier
    phaseNum += 1
  }

  const selectedRoadmap = Array.from(selectedSet)
    .sort((a, b) => {
      const pa = phaseMap.get(a) || 1
      const pb = phaseMap.get(b) || 1
      if (pa !== pb) return pa - pb
      return activeByKey.get(b).value - activeByKey.get(a).value
    })
    .map((k) => {
      const it = activeByKey.get(k)
      const pNum = phaseMap.get(k) || 1
      return {
        skill: it.skill,
        phase: `Phase ${pNum}`,
        estimatedHours: it.estimatedHours,
        value: it.value,
        priority: it.priority ?? it.value,
        reason: it.reason || '',
        resources: it.resources || [],
        resourceDetails: it.resourceDetails || [],
      }
    })

  const deferredSkills = Array.from(activeByKey.values())
    .filter((it) => !selectedSet.has(it._key))
    .map((it) => ({
      skill: it.skill,
      estimated_hours: it.estimatedHours,
      value: it.value,
    }))
    .sort((a, b) => b.value - a.value)

  const totalVal = Array.from(activeByKey.values()).reduce((acc, it) => acc + Math.max(0, it.value), 0)
  const selectedVal = Array.from(selectedSet).reduce(
    (acc, k) => acc + Math.max(0, activeByKey.get(k).value),
    0,
  )
  const gain = totalVal > 0 ? Math.round((selectedVal / totalVal) * 10000) / 10000 : 0
  const elapsed = ((typeof performance !== 'undefined' ? performance.now() : Date.now()) - t0) || 0.4

  return {
    status: 'ok',
    selectedRoadmap,
    usedHours: Math.round(usedHours * 100) / 100,
    budgetHours: Math.round(budget * 100) / 100,
    projectedCoverageGain: gain,
    updatedReadinessEstimate: Math.min(1, gain),
    deferredSkills,
    solverMs: Math.round(elapsed * 100) / 100,
    offlineClientFallback: true,
  }
}

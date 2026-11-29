import { useEffect, useMemo, useRef, useState } from 'react'
import ELK from 'elkjs/lib/elk.bundled.js'
import { Background, Controls, Handle, Position, ReactFlow } from '@xyflow/react'
import '@xyflow/react/dist/style.css'

const elk = new ELK()

const DAG_STATUS_COLORS = {
  known: '#22c55e',
  inferred: '#38bdf8',
  next_step: '#facc15',
  missing: '#ef4444',
  prerequisite: '#f97316',
  context: '#94a3b8',
}

function SkillDagNode({ data }) {
  const accent = DAG_STATUS_COLORS[data.status] || '#94a3b8'
  const isDeferred = Boolean(data.deferred)

  return (
    <div
      className={`dag-node ${isDeferred ? 'deferred' : ''}`}
      style={{ borderColor: accent }}
      title={`${data.label} (${data.status})`}
    >
      <Handle type="target" position={Position.Left} style={{ background: accent, border: 'none' }} />
      <div className="dag-node-header">
        <span className="dag-status-dot" style={{ background: accent }} />
        <strong className="dag-node-title">{data.label}</strong>
      </div>
      <div className="dag-node-meta">
        {data.phase && <span className="dag-badge">{data.phase}</span>}
        {data.severity && <span className="dag-badge">{data.severity}</span>}
        {data.estimatedHours != null && <span className="dag-badge">{data.estimatedHours}h</span>}
      </div>
      <Handle type="source" position={Position.Right} style={{ background: accent, border: 'none' }} />
    </div>
  )
}

const NODE_TYPES = { skillNode: SkillDagNode }

export default function RoadmapDag({
  graph,
  roadmapBySkill = {},
  completedSkills = [],
  deferredSkillSet = new Set(),
  onSelectSkill,
}) {
  const rawNodes = useMemo(() => graph?.nodes || [], [graph])
  const rawEdges = useMemo(() => graph?.edges || [], [graph])
  const [layoutResult, setLayoutResult] = useState({ nodes: [], edges: [] })
  const rfInstanceRef = useRef(null)
  const lastLayoutKeyRef = useRef('')

  const completedSet = useMemo(
    () => new Set((completedSkills || []).map((s) => String(s).trim().toLowerCase())),
    [completedSkills],
  )

  const layoutKey = useMemo(() => {
    const nodeSig = rawNodes
      .map((n) => `${n.id}:${n.label || ''}:${n.status || ''}:${n.difficulty ?? ''}`)
      .join('|')
    const edgeSig = rawEdges.map((e) => `${e.source}->${e.target}`).join('|')
    const phaseSig = rawNodes
      .map((n) => {
        const key = String(n.label || n.id || '').trim().toLowerCase()
        const rm = roadmapBySkill[key]
        const known = completedSet.has(key) ? '1' : '0'
        const deferred = deferredSkillSet.has(key) ? '1' : '0'
        return `${key}:${rm?.phase || ''}:${rm?.level || ''}:${rm?.estimatedHours ?? ''}:${known}:${deferred}`
      })
      .join('|')
    return `${nodeSig}::${edgeSig}::${phaseSig}`
  }, [rawNodes, rawEdges, roadmapBySkill, completedSet, deferredSkillSet])

  useEffect(() => {
    if (!rawNodes.length) {
      lastLayoutKeyRef.current = ''
      setLayoutResult({ nodes: [], edges: [] })
      return
    }
    if (layoutKey === lastLayoutKeyRef.current) {
      return
    }
    let isActive = true

    const elkGraph = {
      id: 'root',
      layoutOptions: {
        'elk.algorithm': 'layered',
        'elk.direction': 'RIGHT',
        'elk.spacing.nodeNode': '36',
        'elk.layered.spacing.nodeNodeBetweenLayers': '72',
      },
      children: rawNodes.map((n) => ({
        id: n.id,
        width: 196,
        height: 68,
      })),
      edges: rawEdges
        .filter((e) => e.source && e.target && e.source !== e.target)
        .map((e, idx) => ({
          id: `e-${idx}-${e.source}-${e.target}`,
          sources: [e.source],
          targets: [e.target],
        })),
    }

    elk
      .layout(elkGraph)
      .then((positioned) => {
        if (!isActive) return
        const posMap = new Map((positioned.children || []).map((c) => [c.id, { x: c.x || 0, y: c.y || 0 }]))

        const flowNodes = rawNodes.map((n) => {
          const key = String(n.label || n.id || '').trim().toLowerCase()
          const rm = roadmapBySkill[key] || {}
          const pos = posMap.get(n.id) || { x: 0, y: 0 }
          const effectiveStatus = completedSet.has(key) ? 'known' : n.status || 'context'
          const accent = DAG_STATUS_COLORS[effectiveStatus] || '#94a3b8'
          return {
            id: n.id,
            type: 'skillNode',
            position: pos,
            data: {
              id: n.id,
              label: n.label || n.id,
              status: effectiveStatus,
              phase: rm.phase || null,
              severity: rm.level || (n.difficulty ? `Diff ${n.difficulty}` : null),
              estimatedHours: rm.estimatedHours ?? (n.difficulty ? Math.round(6 + n.difficulty * 0.8) : 8),
              deferred: deferredSkillSet.has(key),
              accent,
            },
          }
        })

        const flowEdges = rawEdges
          .filter((e) => e.source && e.target)
          .map((e, idx) => ({
            id: `edge-${idx}-${e.source}-${e.target}`,
            source: e.source,
            target: e.target,
            animated: false,
            style: { stroke: 'rgba(148, 163, 184, 0.55)', strokeWidth: 1.6 },
          }))

        lastLayoutKeyRef.current = layoutKey
        setLayoutResult({ nodes: flowNodes, edges: flowEdges })
        requestAnimationFrame(() => {
          if (isActive) {
            rfInstanceRef.current?.fitView({ padding: 0.22, duration: 0 })
          }
        })
      })
      .catch(() => {
        if (!isActive) return
        const fallbackNodes = rawNodes.map((n, i) => ({
          id: n.id,
          type: 'skillNode',
          position: { x: (i % 4) * 230, y: Math.floor(i / 4) * 96 },
          data: {
            id: n.id,
            label: n.label || n.id,
            status: n.status || 'context',
            phase: null,
            severity: null,
            estimatedHours: 8,
            deferred: false,
          },
        }))
        lastLayoutKeyRef.current = layoutKey
        setLayoutResult({ nodes: fallbackNodes, edges: [] })
        requestAnimationFrame(() => {
          if (isActive) {
            rfInstanceRef.current?.fitView({ padding: 0.22, duration: 0 })
          }
        })
      })

    return () => {
      isActive = false
    }
  }, [layoutKey, rawNodes, rawEdges, roadmapBySkill, completedSet, deferredSkillSet])

  if (!rawNodes.length) {
    return <div className="chip muted">No graph data available for this track.</div>
  }

  return (
    <div className="dag-container" style={{ height: '420px', width: '100%' }}>
      <ReactFlow
        nodes={layoutResult.nodes}
        edges={layoutResult.edges}
        nodeTypes={NODE_TYPES}
        onInit={(instance) => {
          rfInstanceRef.current = instance
          if (layoutResult.nodes.length > 0) {
            requestAnimationFrame(() => {
              instance.fitView({ padding: 0.22, duration: 0 })
            })
          }
        }}
        fitViewOptions={{ padding: 0.22 }}
        minZoom={0.35}
        maxZoom={1.6}
        onNodeClick={(_event, node) => {
          if (onSelectSkill && node?.data?.label) {
            onSelectSkill(node.data.label)
          }
        }}
        proOptions={{ hideAttribution: true }}
      >
        <Background color="rgba(148, 163, 184, 0.14)" gap={18} />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
  )
}

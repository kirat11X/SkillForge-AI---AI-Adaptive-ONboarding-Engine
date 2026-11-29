import { useEffect, useMemo, useState } from 'react'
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

  const completedSet = useMemo(
    () => new Set((completedSkills || []).map((s) => String(s).trim().toLowerCase())),
    [completedSkills],
  )

  useEffect(() => {
    if (!rawNodes.length) {
      return
    }
    let cancelled = false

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
        if (cancelled) return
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

        setLayoutResult({ nodes: flowNodes, edges: flowEdges })
      })
      .catch(() => {
        if (cancelled) return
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
        setLayoutResult({ nodes: fallbackNodes, edges: [] })
      })

    return () => {
      cancelled = true
    }
  }, [rawNodes, rawEdges, roadmapBySkill, completedSet, deferredSkillSet])

  if (!rawNodes.length) {
    return <div className="chip muted">No graph data available for this track.</div>
  }

  return (
    <div className="dag-container">
      <ReactFlow
        nodes={layoutResult.nodes}
        edges={layoutResult.edges}
        nodeTypes={NODE_TYPES}
        fitView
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

import { useQuery } from '@tanstack/react-query'
import type { EChartsOption } from 'echarts'
import { api } from '../lib/api'
import { C } from '../lib/colors'
import type { SkillGraphData } from '../lib/competencyTypes'
import Chart from './Chart'
import Panel from './Panel'

const COLOR: Record<string, string> = {
  met: C.green, close: C.sky, gap: C.red, unassessed: '#cbd5e1', support_ok: '#86efac', support_weak: C.amber,
}
const LEGEND: [string, string][] = [
  ['met', 'Requirement met'], ['close', 'Close'], ['gap', 'Gap'],
  ['unassessed', 'Not enough evidence'], ['support_ok', 'Prerequisite, solid'], ['support_weak', 'Prerequisite, weak'],
]
const esc = (s: string) => s.replace(/[&<>]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' })[c] as string)

export default function SkillGraph({ studentId, roleCode }: { studentId?: string; roleCode: string }) {
  const { data, isLoading, error } = useQuery({
    queryKey: ['skills', 'graph', studentId ?? 'me', roleCode],
    queryFn: () => {
      const q = new URLSearchParams({ role_code: roleCode })
      if (studentId) q.set('student_id', studentId)
      return api<SkillGraphData>(`/api/competency/graph?${q.toString()}`)
    },
  })

  if (isLoading) return <p className="text-slate-500">Loading skill graph...</p>
  if (error) return <p className="text-red-600">{(error as Error).message}</p>
  if (!data) return null

  const nodes = data.nodes.map((n) => ({
    id: n.code,
    name: n.name,
    x: 70 + n.layer * 190,
    y: 40 + n.index * 80,
    symbol: n.in_role ? 'circle' : 'diamond',
    symbolSize: n.in_role ? 14 + (n.importance ?? 1) * 4 : 18,
    itemStyle: { color: COLOR[n.status] },
    info:
      `<b>${esc(n.name)}</b><br/>Current ${n.proficiency}% (confidence ${n.confidence}%)<br/>` +
      (n.in_role ? `Required ${n.required}% · importance ${n.importance}/5` : 'Supporting prerequisite'),
  }))

  const option: EChartsOption = {
    tooltip: { formatter: (p: unknown) => (p as { data?: { info?: string } }).data?.info ?? '' },
    series: [
      {
        type: 'graph',
        layout: 'none',
        roam: true,
        edgeSymbol: ['none', 'arrow'],
        edgeSymbolSize: 8,
        label: { show: true, position: 'bottom', fontSize: 10, width: 100, overflow: 'break' },
        lineStyle: { color: '#94a3b8', width: 1.2, curveness: 0.12 },
        data: nodes,
        links: data.edges,
      },
    ],
  }

  return (
    <Panel
      title={`Skill dependency graph: ${data.role.name}`}
      hint="Arrows point from a prerequisite to the skill that builds on it. Circles are role skills (bigger = more important); diamonds are supporting prerequisites. Scroll to zoom, drag to pan."
    >
      <div className="mb-2 flex flex-wrap gap-3 text-xs text-slate-500">
        {LEGEND.map(([k, label]) => (
          <span key={k} className="flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full" style={{ background: COLOR[k] }} /> {label}
          </span>
        ))}
      </div>
      <Chart option={option} height={Math.max(360, (data.max_index + 1) * 80 + 60)} />
    </Panel>
  )
}
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import type { EChartsOption } from 'echarts'
import { api } from '../../lib/api'
import { pct } from '../../lib/format'
import { C } from '../../lib/colors'
import { axisTooltip } from '../../lib/chartUtils'
import type { DeptDashboardData, StudentRow } from '../../lib/dashTypes'
import Chart from '../../components/Chart'
import KpiCard from '../../components/KpiCard'
import Panel from '../../components/Panel'
import RiskBadge from '../../components/RiskBadge'
import AiPanel from '../../components/AiPanel'
import { DeptInsightsView } from '../../components/AiViews'
import type { DeptInsights } from '../../lib/aiTypes'

function StudentTable({ rows }: { rows: StudentRow[] }) {
  if (rows.length === 0) return <p className="text-sm text-slate-500">None.</p>
  return (
    <table className="w-full text-left text-sm">
      <tbody className="divide-y">
        {rows.map((s) => (
          <tr key={s.id}>
            <td className="py-2">
              <Link to={`/students/${s.id}`} className="font-medium text-indigo-600 hover:underline">
                {s.name}
              </Link>
              <div className="font-mono text-xs text-slate-400">{s.roll_no}</div>
            </td>
            <td className="py-2 text-slate-600">{pct(s.avg_pct)}</td>
            <td className="py-2 text-slate-600">{pct(s.attendance_pct)}</td>
            <td className="py-2 text-right"><RiskBadge level={s.risk_level} /></td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

export default function DeptDashboard() {
  const { code } = useParams()
  const nav = useNavigate()
  const [params, setParams] = useSearchParams()
  const y = Number(params.get('year'))
  const year = y >= 1 && y <= 4 ? y : null

  const { data, isLoading, error } = useQuery({
    queryKey: ['dash', 'dept', code ?? 'own', year],
    queryFn: () => {
      const q = new URLSearchParams()
      if (code) q.set('dept', code)
      if (year) q.set('year', String(year))
      return api<DeptDashboardData>(`/api/dashboard/department?${q.toString()}`)
    },
    placeholderData: keepPreviousData,
  })

  const setYear = (v: number | null) => setParams(v ? { year: String(v) } : {})

  if (isLoading) return <p className="text-slate-500">Loading department data (first load takes a few seconds)...</p>
  if (error) return <p className="text-red-600">{(error as Error).message}</p>
  if (!data) return null

  const k = data.kpis

  const yearOption: EChartsOption = {
    tooltip: { trigger: 'axis' },
    legend: { data: ['Avg marks %', 'Attendance %', 'Pass %'] },
    grid: { left: 40, right: 16, top: 40, bottom: 30 },
    xAxis: { type: 'category', data: data.by_year.map((r) => `Year ${r.year}`) },
    yAxis: { type: 'value', min: 0, max: 100 },
    series: [
      { name: 'Avg marks %', type: 'bar', data: data.by_year.map((r) => r.avg_pct), itemStyle: { color: C.indigo } },
      { name: 'Attendance %', type: 'bar', data: data.by_year.map((r) => r.attendance_pct), itemStyle: { color: C.sky } },
      { name: 'Pass %', type: 'bar', data: data.by_year.map((r) => r.pass_pct), itemStyle: { color: C.green } },
    ],
  }

  const riskOption: EChartsOption = {
    tooltip: { trigger: 'item' },
    legend: { bottom: 0 },
    series: [
      {
        type: 'pie',
        radius: ['45%', '70%'],
        label: { formatter: '{b}: {c}' },
        data: [
          { name: 'Low', value: data.risk.low, itemStyle: { color: C.green } },
          { name: 'Medium', value: data.risk.medium, itemStyle: { color: C.amber } },
          { name: 'High', value: data.risk.high, itemStyle: { color: C.red } },
        ],
      },
    ],
  }

  const histOption = (bins: { label: string; count: number }[], warnFirst: number): EChartsOption => ({
    tooltip: { trigger: 'axis' },
    grid: { left: 40, right: 16, top: 20, bottom: 30 },
    xAxis: { type: 'category', data: bins.map((b) => b.label) },
    yAxis: { type: 'value', name: 'Students' },
    series: [
      {
        type: 'bar',
        data: bins.map((b, i) => ({
          value: b.count,
          itemStyle: { color: i === 0 && warnFirst > 0 ? C.red : i < warnFirst ? C.amber : C.indigo },
        })),
      },
    ],
  })

  const courses = year
    ? data.courses
    : [...data.courses].sort((a, b) => (a.pass_pct ?? 101) - (b.pass_pct ?? 101)).slice(0, 8)
  const courseOption: EChartsOption = {
    tooltip: axisTooltip(courses.map((c) => `${c.code} · ${c.name}`)),
    legend: { data: ['Avg marks %', 'Pass %'] },
    grid: { left: 40, right: 16, top: 40, bottom: 30 },
    xAxis: { type: 'category', data: courses.map((c) => c.code) },
    yAxis: { type: 'value', min: 0, max: 100 },
    series: [
      { name: 'Avg marks %', type: 'bar', data: courses.map((c) => c.avg_pct), itemStyle: { color: C.indigo } },
      { name: 'Pass %', type: 'bar', data: courses.map((c) => c.pass_pct), itemStyle: { color: C.green } },
    ],
  }

  const trendOption: EChartsOption = {
    tooltip: { trigger: 'axis' },
    grid: { left: 40, right: 16, top: 20, bottom: 30 },
    xAxis: { type: 'category', data: data.assessment_trend.map((t) => t.type) },
    yAxis: { type: 'value', min: 0, max: 100 },
    series: [
      {
        name: 'Avg %',
        type: 'line',
        smooth: true,
        data: data.assessment_trend.map((t) => t.avg_pct),
        itemStyle: { color: C.indigo },
        areaStyle: { opacity: 0.1 },
      },
    ],
  }

  return (
    <div className="mx-auto max-w-7xl space-y-4">
      <div>
        <div className="text-sm text-slate-500">
          {code && (
            <>
              <Link to="/admin" className="text-indigo-600 hover:underline">Institute</Link>
              {' › '}
            </>
          )}
          <button onClick={() => setYear(null)} className={year ? 'text-indigo-600 hover:underline' : ''}>
            {data.department.code}
          </button>
          {year && <> › Year {year}</>}
        </div>
        <h1 className="text-2xl font-bold text-slate-900">{data.department.name}</h1>
      </div>

      <div className="flex flex-wrap gap-2">
        {[null, 1, 2, 3, 4].map((v) => (
          <button
            key={v ?? 'all'}
            onClick={() => setYear(v)}
            className={`rounded-full px-3 py-1 text-sm ${
              year === v ? 'bg-indigo-600 text-white' : 'bg-white text-slate-600 hover:bg-slate-50'
            }`}
          >
            {v ? `Year ${v}` : 'All years'}
          </button>
        ))}
      </div>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-6">
        <KpiCard label="Students" value={k.students} />
        <KpiCard label="Avg marks" value={pct(k.avg_pct)} tone={(k.avg_pct ?? 100) < 50 ? 'bad' : 'default'} />
        <KpiCard label="Attendance" value={pct(k.attendance_pct)} tone={(k.attendance_pct ?? 100) < 75 ? 'bad' : 'default'} />
        <KpiCard label="Pass %" value={pct(k.pass_pct)} tone="good" />
        <KpiCard label="High risk" value={k.high_risk} tone="bad" />
        <KpiCard label="Medium risk" value={k.medium_risk} tone="warn" />
      </div>
      <AiPanel<DeptInsights>
        key={`${code ?? 'own'}-${year ?? 'all'}`}
        title="AI insights"
        hint="Observations, possible causes and suggested actions for the current view"
        path="/api/ai/dept-insights"
        body={{ dept: code ?? null, year }}
        render={(d) => <DeptInsightsView data={d} />}
      />

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <Panel title="Performance by year" hint="Click a bar to drill into that year">
            <Chart option={yearOption} onClick={(e) => setYear(data.by_year[e.dataIndex].year)} />
          </Panel>
        </div>
        <Panel title="Risk distribution">
          <Chart option={riskOption} />
        </Panel>
      </div>

      <Panel
        title={year ? `Subjects in Year ${year}` : 'Hardest subjects (lowest pass rate)'}
        hint="Click a bar to open that class"
      >
        <Chart option={courseOption} onClick={(e) => nav(`/classes/${courses[e.dataIndex].offering_id}`)} />
      </Panel>

      <div className="grid gap-4 lg:grid-cols-3">
        <Panel title="Marks distribution (student averages)">
          <Chart option={histOption(data.marks_hist, 2)} height={260} />
        </Panel>
        <Panel title="Attendance distribution">
          <Chart option={histOption(data.att_hist, 2)} height={260} />
        </Panel>
        <Panel title="Assessment trend">
          <Chart option={trendOption} height={260} />
        </Panel>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title="Students needing attention" hint="Sorted by risk score">
          <StudentTable rows={data.at_risk} />
        </Panel>
        <Panel title="Top performers">
          <StudentTable rows={data.top} />
        </Panel>
      </div>
    </div>
  )
}
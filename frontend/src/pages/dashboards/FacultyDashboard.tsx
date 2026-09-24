import { useQuery } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router-dom'
import type { EChartsOption } from 'echarts'
import { api } from '../../lib/api'
import { pct } from '../../lib/format'
import { C } from '../../lib/colors'
import { axisTooltip } from '../../lib/chartUtils'
import type { FacultyDashData } from '../../lib/dashTypes'
import Chart from '../../components/Chart'
import KpiCard from '../../components/KpiCard'
import Panel from '../../components/Panel'
import { useAuth } from '../../store/auth'

export default function FacultyDashboard() {
  const { profile } = useAuth()
  const nav = useNavigate()
  const { data, isLoading, error } = useQuery({
    queryKey: ['dash', 'faculty'],
    queryFn: () => api<FacultyDashData>('/api/dashboard/faculty'),
  })

  if (isLoading) return <p className="text-slate-500">Loading your dashboard (first load takes a few seconds)...</p>
  if (error) return <p className="text-red-600">{(error as Error).message}</p>
  if (!data) return null

  const { kpis: k, classes } = data
  const names = classes.map((c) => `${c.code} · ${c.name}`)
  const open = (i: number) => nav(`/classes/${classes[i].offering_id}`)

  const perfOption: EChartsOption = {
    tooltip: axisTooltip(names),
    legend: { data: ['Avg marks %', 'Pass %', 'Attendance %'] },
    grid: { left: 40, right: 16, top: 40, bottom: 30 },
    xAxis: { type: 'category', data: classes.map((c) => c.code) },
    yAxis: { type: 'value', min: 0, max: 100 },
    series: [
      { name: 'Avg marks %', type: 'bar', data: classes.map((c) => c.avg_pct), itemStyle: { color: C.indigo } },
      { name: 'Pass %', type: 'bar', data: classes.map((c) => c.pass_pct), itemStyle: { color: C.green } },
      { name: 'Attendance %', type: 'bar', data: classes.map((c) => c.attendance_pct), itemStyle: { color: C.sky } },
    ],
  }

  const riskOption: EChartsOption = {
    tooltip: axisTooltip(names, ''),
    legend: { data: ['High', 'Medium', 'Low'] },
    grid: { left: 40, right: 16, top: 40, bottom: 30 },
    xAxis: { type: 'category', data: classes.map((c) => c.code) },
    yAxis: { type: 'value', name: 'Students' },
    series: [
      { name: 'High', type: 'bar', stack: 'r', data: classes.map((c) => c.high), itemStyle: { color: C.red } },
      { name: 'Medium', type: 'bar', stack: 'r', data: classes.map((c) => c.medium), itemStyle: { color: C.amber } },
      { name: 'Low', type: 'bar', stack: 'r', data: classes.map((c) => c.low), itemStyle: { color: C.green } },
    ],
  }

  return (
    <div className="mx-auto max-w-7xl space-y-4">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Faculty Dashboard</h1>
        <p className="text-slate-500">Welcome back, {profile?.full_name}.</p>
      </div>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <KpiCard label="Classes" value={k.classes} />
        <KpiCard label="Students taught" value={k.students} />
        <KpiCard label="Avg marks" value={pct(k.avg_pct)} />
        <KpiCard label="Subject pass %" value={pct(k.pass_pct)} tone="good" />
        <KpiCard label="High-risk students" value={k.high_risk} tone="bad" />
        <Link to="/alerts"><KpiCard label="Open advisee alerts" value={k.open_alerts} tone="warn" /></Link>
        <Link to="/meetings"><KpiCard label="Upcoming meetings" value={k.upcoming_meetings} /></Link>
      </div>

      {classes.length === 0 ? (
        <p className="rounded-xl bg-white p-6 text-center text-slate-500">No classes are assigned to you yet.</p>
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          <Panel title="Class performance" hint="Click a bar to open the class">
            <Chart option={perfOption} onClick={(e) => open(e.dataIndex)} />
          </Panel>
          <Panel title="Risk by class" hint="Click a bar to open the class">
            <Chart option={riskOption} onClick={(e) => open(e.dataIndex)} />
          </Panel>
        </div>
      )}
    </div>
  )
}
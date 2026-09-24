import { useQuery } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router-dom'
import type { EChartsOption } from 'echarts'
import { api } from '../../lib/api'
import { pct } from '../../lib/format'
import { C } from '../../lib/colors'
import type { InstituteData } from '../../lib/dashTypes'
import Chart from '../../components/Chart'
import KpiCard from '../../components/KpiCard'
import Panel from '../../components/Panel'

export default function InstituteDashboard() {
  const nav = useNavigate()
  const { data, isLoading, error } = useQuery({
    queryKey: ['dash', 'institute'],
    queryFn: () => api<InstituteData>('/api/dashboard/institute'),
  })

  if (isLoading) return <p className="text-slate-500">Loading institute data (the first load can take 10 to 20 seconds)...</p>
  if (error) return <p className="text-red-600">{(error as Error).message}</p>
  if (!data) return null

  const ds = data.departments
  const t = data.totals
  const go = (i: number) => nav(`/departments/${ds[i].code}`)

  const compareOption: EChartsOption = {
    tooltip: { trigger: 'axis' },
    legend: { data: ['Avg marks %', 'Attendance %', 'Pass %'] },
    grid: { left: 40, right: 16, top: 40, bottom: 30 },
    xAxis: { type: 'category', data: ds.map((d) => d.code) },
    yAxis: { type: 'value', min: 0, max: 100 },
    series: [
      { name: 'Avg marks %', type: 'bar', data: ds.map((d) => d.avg_pct), itemStyle: { color: C.indigo } },
      { name: 'Attendance %', type: 'bar', data: ds.map((d) => d.attendance_pct), itemStyle: { color: C.sky } },
      { name: 'Pass %', type: 'bar', data: ds.map((d) => d.pass_pct), itemStyle: { color: C.green } },
    ],
  }

  const riskOption: EChartsOption = {
    tooltip: { trigger: 'axis' },
    legend: { data: ['High', 'Medium', 'Low'] },
    grid: { left: 40, right: 16, top: 40, bottom: 30 },
    xAxis: { type: 'category', data: ds.map((d) => d.code) },
    yAxis: { type: 'value', name: 'Students' },
    series: [
      { name: 'High', type: 'bar', stack: 'r', data: ds.map((d) => d.high_risk), itemStyle: { color: C.red } },
      { name: 'Medium', type: 'bar', stack: 'r', data: ds.map((d) => d.medium_risk), itemStyle: { color: C.amber } },
      { name: 'Low', type: 'bar', stack: 'r', data: ds.map((d) => d.low_risk), itemStyle: { color: C.green } },
    ],
  }

  return (
    <div className="mx-auto max-w-7xl space-y-4">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Institute Overview</h1>
        <p className="text-slate-500">Compare departments, then click a bar to drill in.</p>
      </div>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-6">
        <KpiCard label="Students" value={t.students} />
        <KpiCard label="Avg marks" value={pct(t.avg_pct)} />
        <KpiCard label="Attendance" value={pct(t.attendance_pct)} />
        <KpiCard label="Pass %" value={pct(t.pass_pct)} tone="good" />
        <KpiCard label="High risk" value={t.high_risk} tone="bad" />
        <KpiCard label="Medium risk" value={t.medium_risk} tone="warn" />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title="Department comparison" hint="Click a bar to open the department">
          <Chart option={compareOption} onClick={(e) => go(e.dataIndex)} />
        </Panel>
        <Panel title="Risk by department" hint="Click a bar to open the department">
          <Chart option={riskOption} onClick={(e) => go(e.dataIndex)} />
        </Panel>
      </div>

      <div className="overflow-x-auto rounded-xl bg-white shadow-sm">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-50 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Department</th>
              <th className="px-4 py-3">Students</th>
              <th className="px-4 py-3">Avg marks</th>
              <th className="px-4 py-3">Attendance</th>
              <th className="px-4 py-3">Pass %</th>
              <th className="px-4 py-3">High risk</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {ds.map((d) => (
              <tr key={d.code} className="hover:bg-slate-50">
                <td className="px-4 py-3">
                  <Link to={`/departments/${d.code}`} className="font-medium text-indigo-600 hover:underline">
                    {d.code}
                  </Link>
                  <div className="text-xs text-slate-400">{d.name}</div>
                </td>
                <td className="px-4 py-3">{d.students}</td>
                <td className="px-4 py-3">{pct(d.avg_pct)}</td>
                <td className="px-4 py-3">{pct(d.attendance_pct)}</td>
                <td className="px-4 py-3">{pct(d.pass_pct)}</td>
                <td className="px-4 py-3 text-red-600">{d.high_risk}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
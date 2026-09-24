import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import type { EChartsOption } from 'echarts'
import { api } from '../lib/api'
import { pct } from '../lib/format'
import { C } from '../lib/colors'
import { axisTooltip } from '../lib/chartUtils'
import type { StudentDash } from '../lib/dashTypes'
import Chart from './Chart'
import KpiCard from './KpiCard'
import Panel from './Panel'
import RiskBadge from './RiskBadge'
import AiPanel from './AiPanel'
import { StudentAiView } from './AiViews'
import type { StudentAi } from '../lib/aiTypes'

interface Props {
  studentId?: string
  compact?: boolean
}

export default function StudentCharts({ studentId, compact = false }: Props) {
  const { data, isLoading, error } = useQuery({
    queryKey: ['dash', 'student', studentId ?? 'me'],
    queryFn: () =>
      api<StudentDash>(`/api/dashboard/student${studentId ? `?student_id=${studentId}` : ''}`),
  })

  if (isLoading) return <p className="text-slate-500">Loading charts (first load takes a few seconds)...</p>
  if (error) return <p className="text-red-600">{(error as Error).message}</p>
  if (!data) return null

  const { student: st, summary: s, subjects, trend } = data
  const names = subjects.map((x) => `${x.code} · ${x.name}`)
  const codes = subjects.map((x) => x.code)

  const marksOption: EChartsOption = {
    tooltip: axisTooltip(names),
    legend: { data: ['You', 'Class average'] },
    grid: { left: 40, right: 16, top: 40, bottom: 30 },
    xAxis: { type: 'category', data: codes },
    yAxis: { type: 'value', min: 0, max: 100 },
    series: [
      { name: 'You', type: 'bar', data: subjects.map((x) => x.avg_pct), itemStyle: { color: C.indigo } },
      { name: 'Class average', type: 'bar', data: subjects.map((x) => x.class_avg_pct), itemStyle: { color: C.slate } },
    ],
  }

  const attOption: EChartsOption = {
    tooltip: axisTooltip(names),
    grid: { left: 40, right: 16, top: 20, bottom: 30 },
    xAxis: { type: 'category', data: codes },
    yAxis: { type: 'value', min: 0, max: 100 },
    series: [
      {
        name: 'Attendance %',
        type: 'bar',
        data: subjects.map((x) => ({
          value: x.attendance_pct,
          itemStyle: { color: (x.attendance_pct ?? 100) < 75 ? C.red : C.green },
        })),
        markLine: {
          symbol: 'none',
          data: [{ yAxis: 75 }],
          lineStyle: { color: C.red, type: 'dashed' },
          label: { formatter: '75% minimum' },
        },
      },
    ],
  }

  const trendOption: EChartsOption = {
    tooltip: { trigger: 'axis' },
    legend: { data: ['You', 'Class average'] },
    grid: { left: 40, right: 16, top: 40, bottom: 30 },
    xAxis: { type: 'category', data: trend.map((t) => t.type) },
    yAxis: { type: 'value', min: 0, max: 100 },
    series: [
      { name: 'You', type: 'line', smooth: true, data: trend.map((t) => t.you), itemStyle: { color: C.indigo } },
      { name: 'Class average', type: 'line', smooth: true, data: trend.map((t) => t.class_avg), itemStyle: { color: C.slate } },
    ],
  }

  const trendText = s.trend > 0 ? `+${s.trend}` : `${s.trend}`

  return (
    <div className="space-y-4">
      {!compact && (
        <>
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-white p-6 shadow-sm">
            <div>
              <h1 className="text-2xl font-bold text-slate-900">{st.full_name}</h1>
              <p className="text-slate-500">
                {st.roll_no} · {st.department.code} · Year {st.year} · Section {st.section}
              </p>
            </div>
            <div className="text-right">
              <div className="mb-1 text-xs uppercase text-slate-400">Risk level</div>
              <RiskBadge level={s.risk_level} />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <KpiCard label="Attendance" value={pct(s.attendance_pct)} tone={(s.attendance_pct ?? 100) < 75 ? 'bad' : 'default'} />
            <KpiCard label="Average marks" value={pct(s.avg_pct)} tone={(s.avg_pct ?? 100) < 50 ? 'bad' : 'default'} />
            <KpiCard label="Failing subjects" value={s.failing_subjects} tone={s.failing_subjects > 0 ? 'bad' : 'default'} />
            <KpiCard label="Marks trend" value={`${trendText} pts`} tone={s.trend <= -8 ? 'bad' : 'default'} />
          </div>

          {s.reasons.length > 0 && (
            <div className="rounded-xl border border-amber-200 bg-amber-50 p-4">
              <h2 className="font-semibold text-amber-900">Areas that need attention</h2>
              <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-amber-900">
                {s.reasons.map((r) => <li key={r}>{r}</li>)}
              </ul>
            </div>
          )}

          {data.upcoming_meetings.length > 0 && (
            <div className="rounded-xl bg-white p-4 shadow-sm">
              <div className="flex items-center justify-between">
                <h2 className="font-semibold text-slate-900">Upcoming meetings</h2>
                <Link to="/meetings" className="text-sm text-indigo-600 hover:underline">Open meetings</Link>
              </div>
              <ul className="mt-2 space-y-1 text-sm text-slate-600">
                {data.upcoming_meetings.map((m) => (
                  <li key={m.id}>
                    {new Date(m.scheduled_at).toLocaleString()} · {m.location} · {m.status}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title="Marks by subject" hint="Your average vs your class average">
          <Chart option={marksOption} />
        </Panel>
        <Panel title="Attendance by subject" hint="Red bars are below the 75% minimum">
          <Chart option={attOption} />
        </Panel>
      </div>
      <Panel title="Assessment trend" hint="Your average across each assessment vs the class">
        <Chart option={trendOption} height={260} />
      </Panel>

      <AiPanel<StudentAi>
        key={studentId ?? 'me'}
        title="AI recommendations"
        hint="Strengths, focus areas and a weekly plan based on the marks and attendance above"
        path="/api/ai/student"
        body={{ student_id: studentId ?? null }}
        render={(d) => <StudentAiView data={d} />}
      />
    </div>
  )
}
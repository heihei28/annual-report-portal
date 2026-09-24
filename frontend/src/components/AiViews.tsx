import type { AlertAi, DeptInsights, StudentAi } from '../lib/aiTypes'

function List({ title, items }: { title: string; items: string[] }) {
  if (!items?.length) return null
  return (
    <div>
      <h4 className="text-sm font-semibold text-slate-800">{title}</h4>
      <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-slate-700">
        {items.map((x, i) => <li key={i}>{x}</li>)}
      </ul>
    </div>
  )
}

export function DeptInsightsView({ data }: { data: DeptInsights }) {
  return (
    <div className="space-y-3">
      <p className="font-medium text-slate-900">{data.headline}</p>
      <div className="grid gap-4 md:grid-cols-3">
        <List title="What stands out" items={data.observations} />
        <List title="Possible causes" items={data.possible_causes} />
        <List title="Suggested actions" items={data.actions} />
      </div>
    </div>
  )
}

export function AlertAiView({ data, onUse }: { data: AlertAi; onUse: (text: string) => void }) {
  return (
    <div className="space-y-3">
      <p className="text-sm text-slate-800">{data.summary}</p>
      <div className="grid gap-4 md:grid-cols-2">
        <List title="Possible factors to discuss" items={data.likely_factors} />
        <List title="Suggested interventions" items={data.interventions} />
      </div>
      {[
        ['Draft message to student', data.student_message],
        ['Draft message to parent', data.parent_message],
      ].map(([label, text]) => (
        <div key={label} className="rounded-lg bg-white p-3 text-sm ring-1 ring-violet-100">
          <div className="text-xs font-semibold uppercase text-slate-400">{label}</div>
          <p className="mt-1 text-slate-700">{text}</p>
          <button onClick={() => onUse(text)} className="mt-2 text-xs text-violet-700 hover:underline">
            Use as my message
          </button>
        </div>
      ))}
      <p className="text-xs text-slate-500">
        "Use as my message" only fills the message box in the action panel below. Nothing is sent until you confirm.
      </p>
    </div>
  )
}

export function StudentAiView({ data }: { data: StudentAi }) {
  return (
    <div className="space-y-3">
      <p className="text-sm text-slate-800">{data.summary}</p>
      <div className="grid gap-4 md:grid-cols-3">
        <List title="Strengths" items={data.strengths} />
        <List title="Focus areas" items={data.focus_areas} />
        <List title="Suggested plan" items={data.plan} />
      </div>
    </div>
  )
}
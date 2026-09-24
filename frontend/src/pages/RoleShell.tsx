import { useState } from 'react'
import { api } from '../lib/api'
import { useAuth } from '../store/auth'

export default function RoleShell({ title }: { title: string }) {
  const { profile } = useAuth()
  const [result, setResult] = useState('')

  const call = async (path: string) => {
    setResult('Calling ' + path + ' ...')
    try {
      const data = await api<unknown>(path)
      setResult(`OK ${path}\n` + JSON.stringify(data, null, 2))
    } catch (e) {
      setResult(`FAILED ${path}\n` + (e as Error).message)
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">{title}</h1>
        <p className="text-slate-500">Welcome back, {profile?.full_name}. Dashboards arrive in the next steps.</p>
      </div>
      <div className="rounded-xl bg-white p-6 shadow-sm">
        <h2 className="font-semibold text-slate-900">Backend connection test</h2>
        <div className="mt-4 flex gap-3">
          <button
            onClick={() => void call('/api/me')}
            className="rounded-lg bg-indigo-600 px-3 py-2 text-sm text-white hover:bg-indigo-700"
          >
            GET /api/me
          </button>
          <button
            onClick={() => void call('/api/hod-only')}
            className="rounded-lg bg-slate-800 px-3 py-2 text-sm text-white hover:bg-slate-900"
          >
            GET /api/hod-only
          </button>
        </div>
        {result && (
          <pre className="mt-4 overflow-x-auto rounded-lg bg-slate-900 p-4 text-xs text-green-300">
            {result}
          </pre>
        )}
      </div>
    </div>
  )
}
import { useState } from 'react'
import { api } from '../lib/api'
import { useAuth } from '../store/auth'

export default function RoleShell({ title }: { title: string }) {
  const { profile, signOut } = useAuth()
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
    <div className="min-h-screen bg-slate-100">
      <header className="flex items-center justify-between bg-white px-6 py-4 shadow-sm">
        <h1 className="text-lg font-semibold text-slate-900">{title}</h1>
        <div className="flex items-center gap-4">
          <div className="text-right text-sm">
            <div className="font-medium text-slate-900">{profile?.full_name}</div>
            <div className="text-slate-500">
              {profile?.role}
              {profile?.departments ? ` · ${profile.departments.code}` : ''}
            </div>
          </div>
          <button
            onClick={() => void signOut()}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm hover:bg-slate-50"
          >
            Sign out
          </button>
        </div>
      </header>

      <main className="mx-auto max-w-2xl p-6">
        <div className="rounded-xl bg-white p-6 shadow-sm">
          <h2 className="font-semibold text-slate-900">Backend connection test</h2>
          <p className="mt-1 text-sm text-slate-500">
            Dashboards for this role will be built here in later steps.
          </p>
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
      </main>
    </div>
  )
}
import { useEffect, useRef, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { Bot, Check, Send, X } from 'lucide-react'
import { api } from '../lib/api'
import { useAuth, type Role } from '../store/auth'

type CardState = 'pending' | 'busy' | 'done' | 'cancelled' | 'error'

interface Card {
  id: string
  tool: string
  summary: string
  details: string[]
  state?: CardState
  note?: string
}

interface Msg {
  role: 'user' | 'assistant'
  text: string
  cards?: Card[]
}

const SUGGESTIONS: Record<Role, string[]> = {
  faculty: [
    'Which of my advisees are high risk?',
    'Summarise 26CSE009',
    'Message 26CSE009 asking them to meet me this week, and include the parent',
  ],
  hod: ['Who are the high-risk students in Year 2?', 'Show my upcoming meetings'],
  admin: ['List the high-risk students across the institute', 'Summarise 26CSE009'],
  student: ['How am I doing this semester?', 'Do I have any meetings?', 'Which subjects should I focus on?'],
  parent: ["How is my child doing?", 'Do we have any meetings scheduled?'],
}

export default function Assistant() {
  const { profile } = useAuth()
  const qc = useQueryClient()
  const [msgs, setMsgs] = useState<Msg[]>([])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const bottom = useRef<HTMLDivElement>(null)

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: 'smooth' })
  }, [msgs, busy])

  if (!profile) return null

  const patchCard = (id: string, patch: Partial<Card>) =>
    setMsgs((prev) =>
      prev.map((m) =>
        m.cards ? { ...m, cards: m.cards.map((c) => (c.id === id ? { ...c, ...patch } : c)) } : m,
      ),
    )

  const send = async (text: string) => {
    const t = text.trim()
    if (!t || busy) return
    const history = msgs.slice(-12).map((m) => ({ role: m.role, text: m.text }))
    setMsgs((prev) => [...prev, { role: 'user', text: t }])
    setInput('')
    setBusy(true)
    setErr('')
    try {
      const r = await api<{ reply: string; actions: Card[] }>('/api/agent/chat', {
        method: 'POST',
        body: JSON.stringify({ message: t, history }),
      })
      setMsgs((prev) => [
        ...prev,
        { role: 'assistant', text: r.reply, cards: r.actions.map((a) => ({ ...a, state: 'pending' as CardState })) },
      ])
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const decide = async (id: string, verb: 'confirm' | 'cancel') => {
    patchCard(id, { state: 'busy' })
    try {
      const r = await api<{ message: string }>(`/api/agent/actions/${id}/${verb}`, { method: 'POST' })
      patchCard(id, { state: verb === 'confirm' ? 'done' : 'cancelled', note: r.message })
      setMsgs((prev) => [
        ...prev,
        { role: 'assistant', text: verb === 'confirm' ? `Done: ${r.message}` : 'Okay, I cancelled that.' },
      ])
      for (const k of ['meetings', 'alerts', 'alert', 'dash']) void qc.invalidateQueries({ queryKey: [k] })
    } catch (e) {
      patchCard(id, { state: 'error', note: (e as Error).message })
    }
  }

  return (
    <div className="mx-auto flex h-[calc(100vh-7rem)] max-w-3xl flex-col">
      <div className="mb-3 flex items-center gap-2">
        <Bot className="h-6 w-6 text-indigo-600" />
        <div>
          <h1 className="text-xl font-bold text-slate-900">Assistant</h1>
          <p className="text-xs text-slate-500">
            It can look things up and prepare actions. Nothing is sent or changed until you confirm.
          </p>
        </div>
      </div>

      <div className="flex-1 space-y-3 overflow-y-auto rounded-xl bg-white p-4 shadow-sm">
        {msgs.length === 0 && (
          <div className="space-y-2">
            <p className="text-sm text-slate-500">Try one of these:</p>
            {SUGGESTIONS[profile.role].map((s) => (
              <button
                key={s}
                onClick={() => void send(s)}
                className="block w-full rounded-lg border border-slate-200 px-3 py-2 text-left text-sm text-slate-700 hover:bg-slate-50"
              >
                {s}
              </button>
            ))}
          </div>
        )}

        {msgs.map((m, i) => (
          <div key={i} className={m.role === 'user' ? 'flex justify-end' : 'flex justify-start'}>
            <div className="max-w-[85%] space-y-2">
              <div
                className={`whitespace-pre-wrap rounded-2xl px-4 py-2 text-sm ${
                  m.role === 'user' ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-800'
                }`}
              >
                {m.text}
              </div>

              {m.cards?.map((c) => (
                <div key={c.id} className="rounded-xl border-2 border-amber-300 bg-amber-50 p-3">
                  <div className="text-xs font-semibold uppercase text-amber-800">Needs your confirmation</div>
                  <div className="mt-1 font-semibold text-slate-900">{c.summary}</div>
                  <ul className="mt-1 space-y-0.5 text-sm text-slate-700">
                    {c.details.map((d, j) => <li key={j}>{d}</li>)}
                  </ul>

                  {(c.state === 'pending' || c.state === 'busy') && (
                    <div className="mt-3 flex gap-2">
                      <button
                        disabled={c.state === 'busy'}
                        onClick={() => void decide(c.id, 'confirm')}
                        className="flex items-center gap-1 rounded-lg bg-green-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-green-700 disabled:opacity-50"
                      >
                        <Check className="h-4 w-4" /> Confirm
                      </button>
                      <button
                        disabled={c.state === 'busy'}
                        onClick={() => void decide(c.id, 'cancel')}
                        className="flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm hover:bg-slate-50 disabled:opacity-50"
                      >
                        <X className="h-4 w-4" /> Cancel
                      </button>
                    </div>
                  )}
                  {c.state === 'done' && <p className="mt-2 text-sm font-medium text-green-700">Done. {c.note}</p>}
                  {c.state === 'cancelled' && <p className="mt-2 text-sm text-slate-500">Cancelled.</p>}
                  {c.state === 'error' && <p className="mt-2 text-sm text-red-600">{c.note}</p>}
                </div>
              ))}
            </div>
          </div>
        ))}

        {busy && <p className="text-sm text-slate-400">Thinking...</p>}
        {err && <p className="text-sm text-red-600">{err}</p>}
        <div ref={bottom} />
      </div>

      <div className="mt-3 flex gap-2">
        <textarea
          rows={2}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault()
              void send(input)
            }
          }}
          placeholder="Ask something or give an instruction... (Enter to send)"
          className="flex-1 resize-none rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-indigo-500"
        />
        <button
          onClick={() => void send(input)}
          disabled={busy || !input.trim()}
          className="rounded-lg bg-indigo-600 px-4 text-white hover:bg-indigo-700 disabled:opacity-50"
          aria-label="Send"
        >
          <Send className="h-5 w-5" />
        </button>
      </div>
    </div>
  )
}
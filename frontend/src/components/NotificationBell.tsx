import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import { Bell } from 'lucide-react'
import { supabase } from '../lib/supabase'
import { useAuth } from '../store/auth'
import type { AppNotification } from '../lib/types'

export default function NotificationBell() {
  const uid = useAuth((s) => s.profile?.id)
  const qc = useQueryClient()
  const nav = useNavigate()
  const [items, setItems] = useState<AppNotification[]>([])
  const [open, setOpen] = useState(false)
  const [toast, setToast] = useState<AppNotification | null>(null)

  useEffect(() => {
    if (!uid) return
    let active = true

    supabase
      .from('notifications')
      .select('*')
      .eq('recipient_id', uid)
      .order('created_at', { ascending: false })
      .limit(20)
      .then(({ data }) => {
        if (active && data) setItems(data as AppNotification[])
      })

    const channel = supabase
      .channel(`notif-${uid}`)
      .on(
        'postgres_changes',
        { event: 'INSERT', schema: 'public', table: 'notifications', filter: `recipient_id=eq.${uid}` },
        (payload) => {
          const n = payload.new as AppNotification
          setItems((prev) => [n, ...prev].slice(0, 20))
          setToast(n)
          // refresh any open alert / meeting screens
          void qc.invalidateQueries({ queryKey: ['alerts'] })
          void qc.invalidateQueries({ queryKey: ['alert'] })
          void qc.invalidateQueries({ queryKey: ['meetings'] })
        },
      )
      .subscribe()

    return () => {
      active = false
      void supabase.removeChannel(channel)
    }
  }, [uid, qc])

  useEffect(() => {
    if (!toast) return
    const t = setTimeout(() => setToast(null), 5000)
    return () => clearTimeout(t)
  }, [toast])

  const unread = items.filter((i) => !i.read_at).length

  const openItem = async (n: AppNotification) => {
    if (!n.read_at) {
      const now = new Date().toISOString()
      await supabase.from('notifications').update({ read_at: now }).eq('id', n.id)
      setItems((prev) => prev.map((i) => (i.id === n.id ? { ...i, read_at: now } : i)))
    }
    setOpen(false)
    setToast(null)
    if (n.link) nav(n.link)
  }

  const markAll = async () => {
    if (!uid) return
    const now = new Date().toISOString()
    await supabase.from('notifications').update({ read_at: now }).eq('recipient_id', uid).is('read_at', null)
    setItems((prev) => prev.map((i) => ({ ...i, read_at: i.read_at ?? now })))
  }

  return (
    <div className="relative">
      <button
        onClick={() => setOpen((o) => !o)}
        className="relative rounded-lg p-2 hover:bg-slate-100"
        aria-label="Notifications"
      >
        <Bell className="h-5 w-5 text-slate-600" />
        {unread > 0 && (
          <span className="absolute -right-0.5 -top-0.5 grid h-4 min-w-4 place-items-center rounded-full bg-red-600 px-1 text-[10px] font-bold text-white">
            {unread}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute right-0 z-50 mt-2 w-80 rounded-xl bg-white shadow-xl ring-1 ring-slate-200">
          <div className="flex items-center justify-between border-b px-4 py-2">
            <span className="text-sm font-semibold">Notifications</span>
            <button onClick={() => void markAll()} className="text-xs text-indigo-600 hover:underline">
              Mark all read
            </button>
          </div>
          <div className="max-h-96 overflow-y-auto">
            {items.length === 0 && <p className="p-4 text-sm text-slate-500">Nothing yet.</p>}
            {items.map((n) => (
              <button
                key={n.id}
                onClick={() => void openItem(n)}
                className={`block w-full border-b px-4 py-3 text-left hover:bg-slate-50 ${
                  n.read_at ? '' : 'bg-indigo-50/60'
                }`}
              >
                <div className="text-sm font-medium text-slate-900">{n.title}</div>
                {n.body && <div className="mt-0.5 line-clamp-2 text-xs text-slate-500">{n.body}</div>}
                <div className="mt-1 text-[10px] text-slate-400">{new Date(n.created_at).toLocaleString()}</div>
              </button>
            ))}
          </div>
        </div>
      )}

      {toast && (
        <button
          onClick={() => void openItem(toast)}
          className="fixed bottom-4 right-4 z-50 w-72 rounded-xl bg-slate-900 p-4 text-left text-white shadow-2xl"
        >
          <div className="text-sm font-semibold">{toast.title}</div>
          {toast.body && <div className="mt-1 line-clamp-2 text-xs text-slate-300">{toast.body}</div>}
        </button>
      )}
    </div>
  )
}
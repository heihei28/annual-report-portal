import { supabase } from './supabase'

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const { data } = await supabase.auth.getSession()
  const isForm = init.body instanceof FormData
  const res = await fetch(`${import.meta.env.VITE_API_URL}${path}`, {
    ...init,
    headers: {
      ...(isForm ? {} : { 'Content-Type': 'application/json' }),
      ...(init.headers ?? {}),
      Authorization: `Bearer ${data.session?.access_token ?? ''}`,
    },
  })
  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    const d = body.detail
    const msg = Array.isArray(d) ? d.map((x: { msg: string }) => x.msg).join('; ') : (d ?? res.statusText)
    throw new Error(`${res.status}: ${msg}`)
  }
  return res.json() as Promise<T>
}
import { create } from 'zustand'
import type { Session } from '@supabase/supabase-js'
import { supabase } from '../lib/supabase'

export type Role = 'student' | 'parent' | 'faculty' | 'hod' | 'admin'

export const ROLE_HOME: Record<Role, string> = {
  student: '/student',
  parent: '/parent',
  faculty: '/faculty',
  hod: '/hod',
  admin: '/admin',
}

export interface Profile {
  id: string
  full_name: string | null
  email: string | null
  role: Role
  department_id: number | null
  departments: { code: string; name: string } | null
}

interface AuthState {
  session: Session | null
  profile: Profile | null
  loading: boolean
  init: () => void
  signIn: (email: string, password: string) => Promise<string | null>
  signOut: () => Promise<void>
}

let started = false

export const useAuth = create<AuthState>((set) => {
  const loadProfile = async (session: Session | null) => {
    if (!session) {
      set({ session: null, profile: null, loading: false })
      return
    }
    const { data, error } = await supabase
      .from('profiles')
      .select('id, full_name, email, role, department_id, departments(code, name)')
      .eq('id', session.user.id)
      .single()
    if (error) console.error('Profile load failed:', error.message)
    set({ session, profile: (data as unknown as Profile) ?? null, loading: false })
  }

  return {
    session: null,
    profile: null,
    loading: true,

    init: () => {
      if (started) return
      started = true
      // Fires once immediately (INITIAL_SESSION) and again on every login/logout.
      // setTimeout avoids a known supabase-js deadlock when calling it inside the callback.
      supabase.auth.onAuthStateChange((_event, session) => {
        setTimeout(() => {
          void loadProfile(session)
        }, 0)
      })
    },

    signIn: async (email, password) => {
      const { error } = await supabase.auth.signInWithPassword({ email, password })
      return error ? error.message : null
    },

    signOut: async () => {
      await supabase.auth.signOut()
    },
  }
})
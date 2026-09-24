import NotificationBell from './NotificationBell'
import { useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { GraduationCap, LogOut, Menu, X } from 'lucide-react'
import { NAV } from '../lib/nav'
import { useAuth } from '../store/auth'


export default function AppLayout() {
  const { profile, signOut } = useAuth()
  const [open, setOpen] = useState(false)
  if (!profile) return null
  const items = NAV[profile.role]

  const sidebar = (
    <div className="flex h-full flex-col bg-slate-900 text-slate-200">
      <div className="flex items-center gap-2 px-5 py-5 text-white">
        <GraduationCap className="h-6 w-6 text-indigo-400" />
        <span className="font-semibold">Annual Report Portal</span>
      </div>
      <nav className="flex-1 space-y-1 px-3">
        {items.map((item) =>
          item.soon ? (
            <div
              key={item.label}
              className="flex cursor-not-allowed items-center gap-3 rounded-lg px-3 py-2 text-sm opacity-40"
            >
              <item.icon className="h-4 w-4" />
              <span className="flex-1">{item.label}</span>
              <span className="rounded bg-slate-700 px-1.5 text-[10px] uppercase">Soon</span>
            </div>
          ) : (
            <NavLink
              key={item.label}
              to={item.to}
              end
              onClick={() => setOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2 text-sm ${
                  isActive ? 'bg-indigo-600 text-white' : 'hover:bg-slate-800'
                }`
              }
            >
              <item.icon className="h-4 w-4" />
              {item.label}
            </NavLink>
          ),
        )}
      </nav>
      <div className="border-t border-slate-800 p-4 text-xs text-slate-400">
        Signed in as <span className="capitalize text-slate-200">{profile.role}</span>
      </div>
    </div>
  )

  return (
    <div className="min-h-screen bg-slate-100">
      {/* desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 hidden w-64 md:block">{sidebar}</aside>

      {/* mobile drawer */}
      {open && (
        <div className="fixed inset-0 z-40 md:hidden">
          <div className="absolute inset-0 bg-black/50" onClick={() => setOpen(false)} />
          <aside className="absolute inset-y-0 left-0 w-64">{sidebar}</aside>
        </div>
      )}

      <div className="md:pl-64">
        <header className="sticky top-0 z-30 flex items-center justify-between bg-white px-4 py-3 shadow-sm md:px-6">
          <button className="md:hidden" onClick={() => setOpen((o) => !o)} aria-label="Menu">
            {open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
          <div className="hidden text-sm text-slate-500 md:block">
            {profile.departments ? profile.departments.name : 'Institute-wide'}
          </div>
          <div className="flex items-center gap-4">
            <NotificationBell />
            <div className="text-right text-sm">
              <div className="font-medium text-slate-900">{profile.full_name}</div>
              <div className="text-slate-500 capitalize">
                {profile.role}
                {profile.departments ? ` · ${profile.departments.code}` : ''}
              </div>
            </div>
            <button
              onClick={() => void signOut()}
              className="flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-sm hover:bg-slate-50"
            >
              <LogOut className="h-4 w-4" />
              <span className="hidden sm:inline">Sign out</span>
            </button>
          </div>
        </header>

        <main className="p-4 md:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
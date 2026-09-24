import { Navigate, Outlet } from 'react-router-dom'
import { ROLE_HOME, useAuth, type Role } from '../store/auth'

export default function ProtectedRoute({ allow }: { allow: Role[] }) {
  const { profile, loading } = useAuth()

  if (loading) {
    return <div className="grid min-h-screen place-items-center text-slate-500">Loading...</div>
  }
  if (!profile) return <Navigate to="/login" replace />
  if (!allow.includes(profile.role)) {
    return <Navigate to={ROLE_HOME[profile.role]} replace />
  }
  return <Outlet />
}
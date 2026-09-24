import { useEffect } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import ProtectedRoute from './components/ProtectedRoute'
import Login from './pages/Login'
import RoleShell from './pages/RoleShell'
import { useAuth } from './store/auth'

export default function App() {
  const init = useAuth((s) => s.init)
  useEffect(() => {
    init()
  }, [init])

  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<Login />} />

        <Route element={<ProtectedRoute allow={['student']} />}>
          <Route path="/student" element={<RoleShell title="Student Portal" />} />
        </Route>
        <Route element={<ProtectedRoute allow={['parent']} />}>
          <Route path="/parent" element={<RoleShell title="Parent Portal" />} />
        </Route>
        <Route element={<ProtectedRoute allow={['faculty']} />}>
          <Route path="/faculty" element={<RoleShell title="Faculty Portal" />} />
        </Route>
        <Route element={<ProtectedRoute allow={['hod']} />}>
          <Route path="/hod" element={<RoleShell title="HoD Portal" />} />
        </Route>
        <Route element={<ProtectedRoute allow={['admin']} />}>
          <Route path="/admin" element={<RoleShell title="Admin Portal" />} />
        </Route>

        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    </BrowserRouter>
  )
}
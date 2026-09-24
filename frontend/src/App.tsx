import { useEffect } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import AppLayout from './components/AppLayout'
import ProtectedRoute from './components/ProtectedRoute'
import Login from './pages/Login'
import Meetings from './pages/Meetings'
import RoleShell from './pages/RoleShell'
import StudentProfile from './pages/StudentProfile'
import AlertDetail from './pages/faculty/AlertDetail'
import Alerts from './pages/faculty/Alerts'
import ClassDetail from './pages/faculty/ClassDetail'
import Classes from './pages/faculty/Classes'
import { useAuth, type Role } from './store/auth'

const ALL: Role[] = ['student', 'parent', 'faculty', 'hod', 'admin']
const STAFF: Role[] = ['faculty', 'hod', 'admin']

export default function App() {
  const init = useAuth((s) => s.init)
  useEffect(() => {
    init()
  }, [init])

  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<Login />} />

        <Route element={<ProtectedRoute allow={ALL} />}>
          <Route element={<AppLayout />}>
            <Route element={<ProtectedRoute allow={['student']} />}>
              <Route path="/student" element={<RoleShell title="Student Dashboard" />} />
            </Route>
            <Route element={<ProtectedRoute allow={['parent']} />}>
              <Route path="/parent" element={<RoleShell title="Parent Dashboard" />} />
            </Route>
            <Route element={<ProtectedRoute allow={['faculty']} />}>
              <Route path="/faculty" element={<RoleShell title="Faculty Dashboard" />} />
            </Route>
            <Route element={<ProtectedRoute allow={['hod']} />}>
              <Route path="/hod" element={<RoleShell title="HoD Dashboard" />} />
            </Route>
            <Route element={<ProtectedRoute allow={['admin']} />}>
              <Route path="/admin" element={<RoleShell title="Admin Dashboard" />} />
            </Route>

            <Route path="/meetings" element={<Meetings />} />

            <Route element={<ProtectedRoute allow={STAFF} />}>
              <Route path="/classes" element={<Classes />} />
              <Route path="/classes/:offeringId" element={<ClassDetail />} />
              <Route path="/students/:studentId" element={<StudentProfile />} />
              <Route path="/alerts" element={<Alerts />} />
              <Route path="/alerts/:alertId" element={<AlertDetail />} />
            </Route>
          </Route>
        </Route>

        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    </BrowserRouter>
  )
}
import { useEffect } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import AppLayout from './components/AppLayout'
import ProtectedRoute from './components/ProtectedRoute'
import Login from './pages/Login'
import Meetings from './pages/Meetings'
import StudentProfile from './pages/StudentProfile'
import DeptDashboard from './pages/dashboards/DeptDashboard'
import FacultyDashboard from './pages/dashboards/FacultyDashboard'
import InstituteDashboard from './pages/dashboards/InstituteDashboard'
import StudentDashboard from './pages/dashboards/StudentDashboard'
import AlertDetail from './pages/faculty/AlertDetail'
import Alerts from './pages/faculty/Alerts'
import ClassDetail from './pages/faculty/ClassDetail'
import Classes from './pages/faculty/Classes'
import { useAuth, type Role } from './store/auth'
import DataEntry from './pages/faculty/DataEntry'
import ReportEditor from './pages/reports/ReportEditor'
import Reports from './pages/reports/Reports'
import Assistant from './pages/Assistant'
import CalendarPage from './pages/Calendar'
import Kanban from './pages/Kanban'
import Skills from './pages/Skills'
import Roadmap from './pages/Roadmap'
import Evaluation from './pages/Evaluation'
import Cohort from './pages/Cohort'
import Teams from './pages/Teams'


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
              <Route path="/student" element={<StudentDashboard />} />
            </Route>
            <Route element={<ProtectedRoute allow={['parent']} />}>
              <Route path="/parent" element={<StudentDashboard />} />
            </Route>
            <Route element={<ProtectedRoute allow={['faculty']} />}>
              <Route path="/faculty" element={<FacultyDashboard />} />
            </Route>
            <Route element={<ProtectedRoute allow={['hod']} />}>
              <Route path="/hod" element={<DeptDashboard />} />
            </Route>
            <Route element={<ProtectedRoute allow={['admin']} />}>
              <Route path="/admin" element={<InstituteDashboard />} />
              <Route path="/departments/:code" element={<DeptDashboard />} />
            </Route>

            <Route element={<ProtectedRoute allow={['student', 'parent']} />}>
              <Route path="/skills" element={<Skills />} />
              <Route path="/roadmap" element={<Roadmap />} />
            </Route>

            <Route path="/meetings" element={<Meetings />} />
            <Route path="/assistant" element={<Assistant />} />
            <Route path="/calendar" element={<CalendarPage />} />

            <Route element={<ProtectedRoute allow={STAFF} />}>
              <Route path="/classes" element={<Classes />} />
              <Route path="/classes/:offeringId" element={<ClassDetail />} />
              <Route path="/students/:studentId" element={<StudentProfile />} />
              <Route path="/students/:studentId/roadmap" element={<Roadmap />} />
              <Route path="/students/:studentId/skills" element={<Skills />} />
              <Route path="/alerts" element={<Alerts />} />
              <Route path="/data-entry" element={<DataEntry />} />
              <Route path="/kanban" element={<Kanban />} />
              <Route path="/alerts/:alertId" element={<AlertDetail />} />
              <Route path="/evaluation" element={<Evaluation />} />
              <Route path="/cohort" element={<Cohort />} />
              <Route path="/teams" element={<Teams />} />
            </Route>
            <Route element={<ProtectedRoute allow={['hod', 'admin']} />}>
              <Route path="/reports" element={<Reports />} />
              <Route path="/reports/:reportId" element={<ReportEditor />} />
            </Route>
          </Route>
        </Route>

        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    </BrowserRouter>
  )
}
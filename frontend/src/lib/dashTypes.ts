import type { Risk, StudentSummary } from './types'

export interface Kpis {
  students: number
  avg_pct: number | null
  attendance_pct: number | null
  pass_pct: number | null
  high_risk: number
  medium_risk: number
  low_risk: number
  failing_subject_total: number
}

export interface YearRow extends Kpis {
  year: number
}

export interface CourseStat {
  offering_id: number
  code: string
  name: string
  year: number
  avg_pct: number | null
  attendance_pct: number | null
  pass_pct: number | null
  students: number
}

export interface Bin {
  label: string
  count: number
}

export interface StudentRow {
  id: string
  name: string
  roll_no: string
  year: number
  risk_level: Risk
  risk_score: number
  attendance_pct: number | null
  avg_pct: number | null
}

export interface DeptDashboardData {
  department: { id: number; code: string; name: string }
  year: number | null
  kpis: Kpis
  by_year: YearRow[]
  risk: { low: number; medium: number; high: number }
  marks_hist: Bin[]
  att_hist: Bin[]
  courses: CourseStat[]
  assessment_trend: { type: string; avg_pct: number; date: string | null }[]
  at_risk: StudentRow[]
  top: StudentRow[]
}

export interface InstituteData {
  departments: (Kpis & { code: string; name: string })[]
  totals: Kpis
}

export interface FacultyClass {
  offering_id: number
  code: string
  name: string
  year: number
  students: number
  avg_pct: number | null
  attendance_pct: number | null
  pass_pct: number | null
  low: number
  medium: number
  high: number
}

export interface FacultyDashData {
  kpis: {
    classes: number
    students: number
    avg_pct: number | null
    pass_pct: number | null
    high_risk: number
    open_alerts: number
    upcoming_meetings: number
  }
  classes: FacultyClass[]
}

export interface StudentDash {
  student: {
    id: string
    full_name: string
    roll_no: string
    year: number
    section: string
    department: { code: string; name: string }
  }
  summary: StudentSummary
  subjects: {
    offering_id: number
    code: string
    name: string
    attendance_pct: number | null
    avg_pct: number | null
    class_avg_pct: number | null
    class_attendance_pct: number | null
  }[]
  trend: { type: string; you: number; class_avg: number | null }[]
  upcoming_meetings: { id: number; scheduled_at: string; location: string | null; status: string }[]
}

export interface Child {
  id: string
  roll_no: string
  name: string
}
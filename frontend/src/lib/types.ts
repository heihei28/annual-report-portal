export type Risk = 'low' | 'medium' | 'high'

export interface OfferingSummary {
  id: number
  course_code: string
  course_name: string
  semester: number
  department: string
  section: string
  academic_year: string
  enrolled: number | null
}

export interface ClassStudent {
  id: string
  roll_no: string
  full_name: string
  year: number
  section: string
  attendance_pct: number | null
  avg_pct: number | null
  risk_level: Risk
  risk_score: number
  subject_attendance_pct: number | null
  subject_avg_pct: number | null
}

export interface ClassDetailResponse {
  offering: OfferingSummary
  students: ClassStudent[]
}

export interface Mark {
  type: string
  held_on: string | null
  score: number
  max: number
  pct: number
}

export interface Subject {
  offering_id: number
  code: string
  name: string
  present: number
  total: number
  attendance_pct: number | null
  avg_pct: number | null
  marks: Mark[]
}

export interface StudentSummary {
  attendance_pct: number | null
  avg_pct: number | null
  failing_subjects: number
  trend: number
  risk_score: number
  risk_level: Risk
  reasons: string[]
}

export interface StudentProfileResponse {
  id: string
  full_name: string
  email: string
  roll_no: string
  department: { code: string; name: string }
  year: number
  section: string
  batch: string | null
  advisor: string | null
  summary: StudentSummary
  subjects: Subject[]
}
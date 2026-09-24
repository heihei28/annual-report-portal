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

export type AlertStatus = 'open' | 'actioned' | 'resolved' | 'dismissed'

export interface AlertItem {
  id: number
  student_id: string
  roll_no: string
  year: number
  student_name: string
  severity: 'medium' | 'high'
  risk_score: number
  reasons: string[]
  metrics: {
    attendance_pct: number | null
    avg_pct: number | null
    failing_subjects: number
    trend: number
  }
  status: AlertStatus
  escalated: boolean
  assigned_name: string | null
  created_at: string
  updated_at: string
}

export interface AlertActionRow {
  id: number
  action_type: string
  notes: string | null
  actor_name: string | null
  created_at: string
}

export type MeetingStatus = 'pending' | 'accepted' | 'reschedule_requested' | 'completed' | 'cancelled'

export interface Meeting {
  id: number
  alert_id: number | null
  student_id: string
  student_name: string
  organizer_name: string
  scheduled_at: string
  location: string | null
  agenda: string | null
  status: MeetingStatus
  response_note: string | null
}

export interface AlertDetailResponse {
  alert: AlertItem
  has_parent: boolean
  actions: AlertActionRow[]
  meetings: Meeting[]
}

export interface AppNotification {
  id: number
  type: string
  title: string
  body: string | null
  link: string | null
  read_at: string | null
  created_at: string
}
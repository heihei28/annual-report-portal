export interface TeamMember {
  student_id: string
  roll_no: string
  name: string | null
  year: number
  readiness: number
  covers: string[]
}

export interface Team {
  no: number
  size: number
  avg_readiness: number
  covered: string[]
  missing: string[]
  members: TeamMember[]
}

export interface TeamPlan {
  role: { code: string; name: string }
  status: string
  status_text: string
  summary: {
    students: number
    teams: number
    excluded: number
    coverage_pct: number
    spread: number
    baseline: { coverage_pct: number; spread: number }
  }
  teams: Team[]
  assignment: { student_id: string; team: number }[]
}

export interface SavedPlan {
  id: number
  name: string
  role_code: string
  metrics: { coverage_pct: number; spread: number; students: number; teams: number }
  created_at: string
  teams: { no: number; members: string[] }[]
}
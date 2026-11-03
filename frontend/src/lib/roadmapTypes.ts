export type ItemKind = 'practice' | 'project' | 'peer_session' | 'assessment' | 'checkpoint'
export type ItemStatus = 'todo' | 'in_progress' | 'done'

export interface RoadmapSkillRef {
  code: string
  name: string
  baseline: number
  target: number
}

export interface Rationale {
  why?: string
  priority?: number
  current?: number
  target?: number
  gap?: number
  readiness_gain?: number
  unlocks?: string[]
  blocked_by?: string[]
  hours_credited_to_projects?: number
  covers?: { skill: string; hours: number }[]
}

export interface RoadmapItem {
  id: number
  seq: number
  week: number
  kind: ItemKind
  title: string
  description: string | null
  hours: number
  skills: RoadmapSkillRef[]
  milestone: string | null
  due_date: string
  status: ItemStatus
  rationale: Rationale
}

export interface RoadmapSummary {
  planned_hours: number
  weeks_used: number
  projects: string[]
  project_hours_saved: number
  diagnostics_skipped: string[]
  skills_planned: number
  skills_to_assess: number
  overflow: { title: string; hours_left: number }[]
}

export interface RoadmapMeta {
  id: number
  role_code: string
  role_name: string
  weekly_hours: number
  horizon_weeks: number
  start_date: string
  readiness_start: number | null
  readiness_projected: number | null
  summary: RoadmapSummary
  created_at: string
  created_by: string | null
}

export interface RoadmapProgress {
  hours_total: number
  hours_done: number
  items_total: number
  items_done: number
  pct: number
}

export interface RoadmapResponse {
  student: { id: string; full_name: string; roll_no: string }
  roadmap: RoadmapMeta | null
  items: RoadmapItem[]
  progress: RoadmapProgress
}
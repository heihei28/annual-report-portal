export interface TraceItem {
  label: string
  source: string
  score: number
  weight: number
  date: string | null
}

export interface SkillRow {
  code: string
  name: string
  group: string
  category: string
  proficiency: number | null
  confidence: number | null
  evidence_count: number
  last_evidence_at: string | null
  trace: { total_weight: number; n: number; top: TraceItem[] } | null
}

export interface RadarPoint {
  group: string
  score: number
  assessed: number
  total: number
}

export interface SkillProfile {
  student: {
    id: string
    full_name: string
    roll_no: string
    year: number
    department: { code: string; name: string }
  }
  radar: RadarPoint[]
  skills: SkillRow[]
}

export interface ReadinessSkill {
  code: string
  name: string
  required: number
  proficiency: number
  confidence: number
  importance: number
  gap: number
  status: 'met' | 'close' | 'gap' | 'unassessed'
}

export interface RoleReadiness {
  role_code: string
  role_name: string
  readiness: number
  confidence: number
  skills: ReadinessSkill[]
}

export interface GapItem {
  code: string
  name: string
  group: string
  action: 'learn' | 'diagnostic' | 'blocked'
  score: number
  in_role: boolean
  current: number
  required: number
  gap: number
  confidence: number
  importance: number
  effort_hours: number
  direct_value: number
  downstream_value: number
  unlocks: string[]
  blocked_by: { code: string; name: string; current: number }[]
  readiness_gain: number
  evidence: { label: string; source: string; score: number; date: string | null }[]
  why: string
}

export interface GapAnalysis {
  role: { code: string; name: string }
  readiness: number
  projected_readiness: number
  projected_from: string[]
  ready: GapItem[]
  blocked: GapItem[]
  params: { beta: number; alpha: number; low_conf: number; weak_prereq: number; support_target: number }
}

export interface GapAi {
  summary: string
  items: { code: string; why: string; first_step: string }[]
}

export interface GraphNode {
  code: string
  name: string
  layer: number
  index: number
  in_role: boolean
  importance: number | null
  required: number | null
  proficiency: number
  confidence: number
  status: 'met' | 'close' | 'gap' | 'unassessed' | 'support_ok' | 'support_weak'
}

export interface SkillGraphData {
  role: { code: string; name: string }
  nodes: GraphNode[]
  edges: { source: string; target: string }[]
  max_layer: number
  max_index: number
}
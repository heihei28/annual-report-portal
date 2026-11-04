export interface Intervention {
  id: number
  department_id: number
  name: string
  description: string | null
  role_code: string
  status: 'planned' | 'running' | 'closed'
  starts_on: string | null
  ends_on: string | null
  members: number
  pre: number
  post: number
}

export interface EvalOptions {
  departments: { id: number; code: string }[]
  roles: { code: string; name: string; dept_codes: string[] }[]
}

export interface Summary {
  n: number
  mean_pre?: number
  mean_post?: number
  mean_change?: number
  improved?: number
  unchanged?: number
  declined?: number
  ci95_change?: [number, number] | null
  hake_gain?: number | null
  cohens_dz?: number | null
  t_p?: number | null
  wilcoxon_p?: number | null
}

export interface EvalReport {
  programme: { id: number; name: string; description: string | null; role_code: string; status: string }
  treatment: Summary
  comparison_group: Summary | null
  comparison: {
    treatment_change: number
    comparison_change: number
    did: number
    ci95_did: [number, number] | null
    welch_p: number | null
    cohens_d: number | null
    baseline_gap: number
  } | null
  verdict: { code: string; text: string }
  skills: { code: string; name: string; pre: number; post: number; change: number }[]
  confidence: { pre: number; post: number } | null
  warnings: string[]
  students: {
    roll_no: string | null; name: string | null; group: 'treatment' | 'comparison'
    pre: number; post: number; change: number; gain: number | null
  }[]
}
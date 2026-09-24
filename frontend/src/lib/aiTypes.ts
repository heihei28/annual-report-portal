export interface DeptInsights {
  headline: string
  observations: string[]
  possible_causes: string[]
  actions: string[]
}

export interface AlertAi {
  summary: string
  likely_factors: string[]
  interventions: string[]
  student_message: string
  parent_message: string
}

export interface StudentAi {
  summary: string
  strengths: string[]
  focus_areas: string[]
  plan: string[]
}
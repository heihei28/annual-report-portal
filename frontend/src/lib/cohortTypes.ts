export interface ClusterGroup {
  id: string
  size: number
  readiness: number
  strengths: string[]
  weaknesses: string[]
  members: { roll_no: string; name: string | null; readiness: number }[]
}

export interface ClusterResult {
  status: 'ok' | 'unreliable' | 'too_few' | 'no_structure'
  message?: string
  role: { code: string; name: string }
  n_total: number
  n_used: number
  n_excluded: number
  k?: number | null
  silhouette?: number | null
  stability?: number | null
  groups: ClusterGroup[]
  points: { x: number; y: number; group: string; roll_no: string; name: string | null }[]
}

export interface Person {
  id: string
  roll_no: string
  name: string | null
  year: number
  readiness: number
}

export interface MentorPair {
  mentee: Person
  mentor: Person
  benefit: number
  skills: { code: string; name: string; mentee: number; mentor: number }[]
}

export interface MentorSuggestion {
  mentees: number
  mentors: number
  pairs: MentorPair[]
  unmatched: Person[]
}

export interface ActivePair {
  id: number
  role_code: string
  skills: string[]
  mentee: string | null
  mentee_roll: string | null
  mentor: string | null
  mentor_roll: string | null
}
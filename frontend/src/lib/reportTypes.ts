export type ReportStatus = 'draft' | 'submitted' | 'approved'

export interface ReportRow {
  id: number
  title: string
  academic_year: string
  template: string
  status: ReportStatus
  department: { code: string; name: string }
  updated_at: string
}

export interface ReportSection {
  key: string
  title: string
  content: string
  default_text: string
}

export interface ReportDetail {
  report: ReportRow
  sections: ReportSection[]
}

export interface ReportMeta {
  templates: { key: string; label: string; sections: string[] }[]
  years: string[]
  departments: string[]
}
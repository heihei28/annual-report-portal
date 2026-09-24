export interface AssessmentInfo {
  id: number
  type: string
  name: string | null
  max_marks: number
  weightage: number | null
  held_on: string | null
}

export interface SheetStudent {
  student_id: string
  roll_no: string
  full_name: string
  score?: number | null
  status?: 'present' | 'absent' | 'od' | null
}

export interface MarksSheet {
  assessment: AssessmentInfo
  students: SheetStudent[]
}

export interface AttendanceSheet {
  date: string
  students: SheetStudent[]
}

export interface UploadResult {
  mode: 'preview' | 'commit'
  total: number
  valid: number
  will_create: number
  will_update: number
  error_count: number
  errors: { row: number; roll_no: string | null; message: string }[]
  sample: Record<string, string | number>[]
  imported?: number
  skipped?: number
}

export interface ImportJob {
  id: number
  user_name: string | null
  kind: 'marks' | 'attendance'
  source: 'manual' | 'file'
  label: string | null
  filename: string | null
  total_rows: number
  imported_rows: number
  error_rows: number
  created_at: string
}
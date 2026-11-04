export interface KanbanBoardSummary { id: number; scope: 'personal' | 'department'; title: string }
export interface KanbanColumn { id: number; board_id: number; title: string; position: number }
export interface KanbanCard {
  id: number; board_id: number; column_id: number; title: string
  description: string | null; assignee_id: string | null; assignee_name: string | null
  due_date: string | null; priority: 'low' | 'normal' | 'high'
  source: 'manual' | 'alert' | 'report' | 'roadmap'; link: string | null
  position: number; created_by_name: string | null
}
export interface KanbanBoardDetail {
  board: { id: number; title: string; scope: string }
  columns: KanbanColumn[]
  cards: KanbanCard[]
}
export interface Assignee { id: string; name: string }
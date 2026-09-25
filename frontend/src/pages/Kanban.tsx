import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { DndContext, useDraggable, useDroppable, type DragEndEvent } from '@dnd-kit/core'
import { Plus, X } from 'lucide-react'
import { api } from '../lib/api'
import type { Assignee, KanbanBoardDetail, KanbanBoardSummary, KanbanCard } from '../lib/kanbanTypes'

const PRIORITY_DOT: Record<string, string> = { low: 'bg-slate-300', normal: 'bg-sky-400', high: 'bg-red-500' }

function Card({ card }: { card: KanbanCard }) {
  const { attributes, listeners, setNodeRef, transform, isDragging } = useDraggable({ id: `card-${card.id}` })
  const style = transform ? { transform: `translate(${transform.x}px, ${transform.y}px)`, zIndex: 50 } : undefined
  return (
    <div
      ref={setNodeRef}
      style={style}
      {...listeners}
      {...attributes}
      className={`cursor-grab rounded-lg border border-slate-200 bg-white p-3 text-sm shadow-sm active:cursor-grabbing ${isDragging ? 'opacity-50' : ''}`}
    >
      <div className="flex items-start justify-between gap-2">
        <span className="font-medium text-slate-900">{card.title}</span>
        <span className={`mt-1 h-2 w-2 shrink-0 rounded-full ${PRIORITY_DOT[card.priority]}`} />
      </div>
      {card.description && <p className="mt-1 text-xs text-slate-500">{card.description}</p>}
      <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-slate-400">
        {card.due_date && <span>Due {card.due_date}</span>}
        {card.assignee_name && <span>· {card.assignee_name}</span>}
        {card.source !== 'manual' && (
          <span className="rounded bg-slate-100 px-1.5 py-0.5 capitalize text-slate-500">{card.source}</span>
        )}
      </div>
    </div>
  )
}

function Column({ id, title, cards }: { id: number; title: string; cards: KanbanCard[] }) {
  const { setNodeRef, isOver } = useDroppable({ id: `col-${id}` })
  return (
    <div ref={setNodeRef} className={`min-h-[200px] flex-1 rounded-xl p-3 ${isOver ? 'bg-indigo-50' : 'bg-slate-100'}`}>
      <div className="mb-2 flex items-center justify-between px-1">
        <h3 className="text-sm font-semibold text-slate-700">{title}</h3>
        <span className="text-xs text-slate-400">{cards.length}</span>
      </div>
      <div className="space-y-2">{cards.map((c) => <Card key={c.id} card={c} />)}</div>
    </div>
  )
}

function NewCard({ boardId, columnId, assignees, onDone }: {
  boardId: number; columnId: number; assignees: Assignee[]; onDone: () => void
}) {
  const [open, setOpen] = useState(false)
  const [title, setTitle] = useState('')
  const [due, setDue] = useState('')
  const [assignee, setAssignee] = useState('')
  const [priority, setPriority] = useState<'low' | 'normal' | 'high'>('normal')

  const create = useMutation({
    mutationFn: () =>
      api(`/api/kanban/boards/${boardId}/cards`, {
        method: 'POST',
        body: JSON.stringify({ column_id: columnId, title: title.trim(), due_date: due || null, assignee_id: assignee || null, priority }),
      }),
    onSuccess: () => { setTitle(''); setDue(''); setAssignee(''); setPriority('normal'); setOpen(false); onDone() },
  })

  if (!open) {
    return (
      <button onClick={() => setOpen(true)} className="mt-2 flex w-full items-center gap-1 rounded-lg border border-dashed border-slate-300 px-2 py-1.5 text-xs text-slate-500 hover:bg-white">
        <Plus className="h-3.5 w-3.5" /> Add card
      </button>
    )
  }
  return (
    <div className="mt-2 space-y-2 rounded-lg border border-slate-300 bg-white p-2">
      <input autoFocus placeholder="Card title" value={title} onChange={(e) => setTitle(e.target.value)}
        className="w-full rounded border border-slate-200 px-2 py-1 text-sm" />
      <div className="flex gap-1">
        <input type="date" value={due} onChange={(e) => setDue(e.target.value)} className="w-1/2 rounded border border-slate-200 px-2 py-1 text-xs" />
        <select value={priority} onChange={(e) => setPriority(e.target.value as typeof priority)} className="w-1/2 rounded border border-slate-200 px-2 py-1 text-xs">
          <option value="low">Low</option><option value="normal">Normal</option><option value="high">High</option>
        </select>
      </div>
      {assignees.length > 1 && (
        <select value={assignee} onChange={(e) => setAssignee(e.target.value)} className="w-full rounded border border-slate-200 px-2 py-1 text-xs">
          <option value="">Assign to me</option>
          {assignees.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
        </select>
      )}
      <div className="flex gap-2">
        <button onClick={() => create.mutate()} disabled={!title.trim() || create.isPending}
          className="rounded bg-indigo-600 px-2 py-1 text-xs font-medium text-white hover:bg-indigo-700 disabled:opacity-50">
          Add
        </button>
        <button onClick={() => setOpen(false)} className="rounded px-2 py-1 text-xs text-slate-500 hover:bg-slate-100">
          <X className="h-3.5 w-3.5" />
        </button>
      </div>
      {create.error && <p className="text-xs text-red-600">{(create.error as Error).message}</p>}
    </div>
  )
}

export default function Kanban() {
  const qc = useQueryClient()
  const [boardId, setBoardId] = useState<number | null>(null)

  const boards = useQuery({ queryKey: ['kanban-boards'], queryFn: () => api<KanbanBoardSummary[]>('/api/kanban/boards') })
  const current = boardId ?? boards.data?.[0]?.id ?? null

  const detail = useQuery({
    queryKey: ['kanban-board', current],
    queryFn: () => api<KanbanBoardDetail>(`/api/kanban/boards/${current}`),
    enabled: current !== null,
  })
  const assignees = useQuery({
    queryKey: ['kanban-assignees', current],
    queryFn: () => api<Assignee[]>(`/api/kanban/boards/${current}/assignees`),
    enabled: current !== null,
  })

  const move = useMutation({
    mutationFn: (v: { cardId: number; columnId: number; position: number }) =>
      api(`/api/kanban/cards/${v.cardId}/move`, { method: 'PATCH', body: JSON.stringify({ column_id: v.columnId, position: v.position }) }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ['kanban-board', current] }),
  })

  const onDragEnd = (e: DragEndEvent) => {
    if (!e.over || !detail.data) return
    const cardId = Number(String(e.active.id).replace('card-', ''))
    const overId = String(e.over.id)
    const targetColId = overId.startsWith('col-')
      ? Number(overId.replace('col-', ''))
      : detail.data.cards.find((c) => `card-${c.id}` === overId)?.column_id
    if (!targetColId) return
    const position = detail.data.cards.filter((c) => c.column_id === targetColId).length
    move.mutate({ cardId, columnId: targetColId, position })
  }

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Tasks</h1>
        <p className="text-slate-500">Drag cards between columns. Your personal board is private; the department board is shared.</p>
      </div>

      {boards.data && (
        <div className="flex gap-2">
          {boards.data.map((b) => (
            <button key={b.id} onClick={() => setBoardId(b.id)}
              className={`rounded-full px-3 py-1.5 text-sm ${current === b.id ? 'bg-indigo-600 text-white' : 'bg-white text-slate-600 hover:bg-slate-50'}`}>
              {b.title}
            </button>
          ))}
        </div>
      )}

      {detail.isLoading && <p className="text-slate-500">Loading board...</p>}
      {detail.error && <p className="text-red-600">{(detail.error as Error).message}</p>}

      {detail.data && (
        <DndContext onDragEnd={onDragEnd}>
          <div className="flex gap-4 overflow-x-auto pb-2">
            {detail.data.columns.map((col) => {
              const cards = detail.data!.cards.filter((c) => c.column_id === col.id)
              return (
                <div key={col.id} className="w-72 shrink-0">
                  <Column id={col.id} title={col.title} cards={cards} />
                  {current !== null && (
                    <NewCard boardId={current} columnId={col.id} assignees={assignees.data ?? []}
                      onDone={() => void qc.invalidateQueries({ queryKey: ['kanban-board', current] })} />
                  )}
                </div>
              )
            })}
          </div>
        </DndContext>
      )}
    </div>
  )
}
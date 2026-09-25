-- =========================================================
-- 007: Calendar notes + Kanban boards
-- =========================================================

create table public.calendar_notes (
  id bigserial primary key,
  department_id int not null references public.departments(id),
  title text not null,
  note_type text not null default 'other' check (note_type in ('exam', 'deadline', 'holiday', 'other')),
  start_date date not null,
  end_date date,
  description text,
  created_by uuid references public.profiles(id),
  created_at timestamptz not null default now()
);
create index on public.calendar_notes (department_id, start_date);

create table public.kanban_boards (
  id bigserial primary key,
  department_id int not null references public.departments(id),
  owner_id uuid references public.profiles(id),  -- null = shared department board
  scope text not null check (scope in ('personal', 'department')),
  title text not null,
  created_at timestamptz not null default now()
);
create unique index one_personal_board_per_user
  on public.kanban_boards (owner_id) where scope = 'personal';
create unique index one_dept_board_per_dept
  on public.kanban_boards (department_id) where scope = 'department';

create table public.kanban_columns (
  id bigserial primary key,
  board_id bigint not null references public.kanban_boards(id) on delete cascade,
  title text not null,
  position int not null default 0
);

create table public.kanban_cards (
  id bigserial primary key,
  board_id bigint not null references public.kanban_boards(id) on delete cascade,
  column_id bigint not null references public.kanban_columns(id) on delete cascade,
  title text not null,
  description text,
  assignee_id uuid references public.profiles(id),
  due_date date,
  priority text not null default 'normal' check (priority in ('low', 'normal', 'high')),
  source text not null default 'manual' check (source in ('manual', 'alert', 'report')),
  link text,
  position int not null default 0,
  created_by uuid references public.profiles(id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index on public.kanban_cards (board_id, column_id);

alter table public.calendar_notes enable row level security;
alter table public.kanban_boards  enable row level security;
alter table public.kanban_columns enable row level security;
alter table public.kanban_cards   enable row level security;
-- Same pattern as ai_cache: RLS is on, but there are no policies. All reads and
-- writes for these four tables go through the backend (service-role key), which
-- checks department and board ownership itself in kanban.py and calendar_service.py.
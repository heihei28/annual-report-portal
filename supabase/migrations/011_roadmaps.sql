create table public.learning_activities (
  id serial primary key,
  code text unique not null,
  title text not null,
  kind text not null check (kind in ('practice', 'project', 'peer_session', 'assessment')),
  hours int check (hours is null or hours between 1 and 100),
  dept_codes text[],            -- null = applies to every department
  description text
);

create table public.activity_skills (
  activity_id int not null references public.learning_activities(id) on delete cascade,
  skill_id int not null references public.skills(id) on delete cascade,
  weight numeric not null default 1 check (weight > 0 and weight <= 1),
  primary key (activity_id, skill_id)
);

create table public.roadmaps (
  id bigserial primary key,
  student_id uuid not null references public.students(id) on delete cascade,
  role_code text not null,
  role_name text not null,
  weekly_hours int not null check (weekly_hours between 2 and 20),
  horizon_weeks int not null check (horizon_weeks between 4 and 24),
  start_date date not null,
  status text not null default 'active' check (status in ('active', 'archived')),
  readiness_start numeric,
  readiness_projected numeric,
  summary jsonb not null default '{}',
  algo_version text not null,
  created_by uuid references public.profiles(id),
  created_at timestamptz not null default now()
);
create unique index one_active_roadmap_per_student
  on public.roadmaps (student_id) where status = 'active';

create table public.roadmap_items (
  id bigserial primary key,
  roadmap_id bigint not null references public.roadmaps(id) on delete cascade,
  seq int not null,
  week int not null,
  kind text not null
    check (kind in ('practice', 'project', 'peer_session', 'assessment', 'checkpoint')),
  title text not null,
  description text,
  hours numeric not null default 0,
  skills jsonb not null default '[]',      -- [{code, name, baseline, target}]
  activity_id int references public.learning_activities(id) on delete set null,
  milestone text,
  due_date date not null,
  status text not null default 'todo' check (status in ('todo', 'in_progress', 'done')),
  completed_at timestamptz,
  rationale jsonb not null default '{}'
);
create index on public.roadmap_items (roadmap_id, week, seq);

alter table public.learning_activities enable row level security;
alter table public.activity_skills     enable row level security;
alter table public.roadmaps            enable row level security;
alter table public.roadmap_items       enable row level security;

create policy "read activities" on public.learning_activities
  for select to authenticated using (true);
create policy "read activity skills" on public.activity_skills
  for select to authenticated using (true);
create policy "read roadmaps" on public.roadmaps
  for select to authenticated using (public.can_view_student(student_id));
create policy "read roadmap items" on public.roadmap_items
  for select to authenticated
  using (exists (select 1 from public.roadmaps r
                 where r.id = roadmap_id and public.can_view_student(r.student_id)));
-- all writes go through the backend

-- let roadmap cards appear on the advisor's Kanban board
alter table public.kanban_cards drop constraint if exists kanban_cards_source_check;
alter table public.kanban_cards add constraint kanban_cards_source_check
  check (source in ('manual', 'alert', 'report', 'roadmap'));
create table public.team_plans (
  id bigserial primary key,
  department_id int not null references public.departments(id),
  name text not null,
  role_code text not null,
  params jsonb not null default '{}',
  metrics jsonb not null default '{}',
  created_by uuid not null references public.profiles(id),
  created_at timestamptz not null default now()
);

create table public.team_members (
  plan_id bigint not null references public.team_plans(id) on delete cascade,
  team_no int not null,
  student_id uuid not null references public.students(id) on delete cascade,
  primary key (plan_id, student_id)
);

-- Backend-only tables (RLS on, no policies), same pattern as the evaluation and mentor tables.
alter table public.team_plans   enable row level security;
alter table public.team_members enable row level security;
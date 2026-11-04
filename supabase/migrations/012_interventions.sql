create table public.interventions (
  id bigserial primary key,
  department_id int not null references public.departments(id),
  name text not null,
  description text,
  role_code text not null,
  starts_on date,
  ends_on date,
  status text not null default 'planned' check (status in ('planned','running','closed')),
  created_by uuid not null references public.profiles(id),
  created_at timestamptz not null default now()
);

create table public.intervention_members (
  intervention_id bigint not null references public.interventions(id) on delete cascade,
  student_id uuid not null references public.students(id) on delete cascade,
  grp text not null check (grp in ('treatment','comparison')),
  primary key (intervention_id, student_id)
);

create table public.intervention_snapshots (
  intervention_id bigint not null references public.interventions(id) on delete cascade,
  student_id uuid not null references public.students(id) on delete cascade,
  phase text not null check (phase in ('pre','post')),
  readiness numeric not null,
  confidence numeric not null,
  skills jsonb not null default '{}',
  taken_at timestamptz not null default now(),
  primary key (intervention_id, student_id, phase)
);

-- RLS on with no policies: only the FastAPI service key can touch these tables.
-- The frontend never reads them directly, and the backend repeats the department check.
alter table public.interventions          enable row level security;
alter table public.intervention_members   enable row level security;
alter table public.intervention_snapshots enable row level security;
create table public.mentor_pairs (
  id bigserial primary key,
  department_id int not null references public.departments(id),
  role_code text not null,
  mentee_id uuid not null references public.students(id) on delete cascade,
  mentor_id uuid not null references public.students(id) on delete cascade,
  skill_codes text[] not null default '{}',
  status text not null default 'active' check (status in ('active','ended')),
  created_by uuid not null references public.profiles(id),
  created_at timestamptz not null default now(),
  ended_at timestamptz,
  check (mentee_id <> mentor_id)
);

-- A student can have only one active mentor at a time.
create unique index mentor_pairs_one_active_mentee
  on public.mentor_pairs (mentee_id) where status = 'active';

-- Backend-only table: RLS on with no policies, same pattern as the evaluation tables.
alter table public.mentor_pairs enable row level security;
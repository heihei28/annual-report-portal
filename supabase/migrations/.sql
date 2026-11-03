create table public.skills (
  id serial primary key,
  code text unique not null,
  name text not null,
  skill_group text not null,
  category text not null check (category in ('technical', 'cognitive', 'professional')),
  dept_codes text[],            -- null = applies to every department
  description text
);

create table public.skill_edges (
  prereq_id int not null references public.skills(id) on delete cascade,
  skill_id int not null references public.skills(id) on delete cascade,
  primary key (prereq_id, skill_id),
  check (prereq_id <> skill_id)
);

create table public.job_roles (
  id serial primary key,
  code text unique not null,
  name text not null,
  dept_codes text[] not null,
  description text
);

create table public.role_skills (
  role_id int not null references public.job_roles(id) on delete cascade,
  skill_id int not null references public.skills(id) on delete cascade,
  required_level numeric not null check (required_level between 0 and 1),
  importance int not null check (importance between 1 and 5),
  primary key (role_id, skill_id)
);

create table public.course_skill_map (
  course_id int not null references public.courses(id) on delete cascade,
  skill_id int not null references public.skills(id) on delete cascade,
  weight numeric not null default 1 check (weight > 0 and weight <= 1),
  primary key (course_id, skill_id)
);

create table public.skill_evidence (
  id bigserial primary key,
  student_id uuid not null references public.students(id) on delete cascade,
  skill_id int not null references public.skills(id) on delete cascade,
  source text not null check (source in
    ('coding_assessment', 'project_rubric', 'faculty_rubric', 'peer_review', 'certification', 'self_report')),
  score numeric not null check (score between 0 and 1),   -- normalised 0..1
  raw_score numeric,
  max_score numeric,
  title text not null,
  evidence_date date not null,
  recorded_by uuid references public.profiles(id),
  verified boolean not null default true,
  created_at timestamptz not null default now()
);
create index on public.skill_evidence (student_id, skill_id);

create table public.student_skill_state (
  student_id uuid not null references public.students(id) on delete cascade,
  skill_id int not null references public.skills(id) on delete cascade,
  proficiency numeric not null,
  confidence numeric not null,
  evidence_count int not null default 0,
  last_evidence_at date,
  trace jsonb not null default '{}',
  algo_version text not null,
  updated_at timestamptz not null default now(),
  primary key (student_id, skill_id)
);

alter table public.skills              enable row level security;
alter table public.skill_edges         enable row level security;
alter table public.job_roles           enable row level security;
alter table public.role_skills         enable row level security;
alter table public.course_skill_map    enable row level security;
alter table public.skill_evidence      enable row level security;
alter table public.student_skill_state enable row level security;

-- the taxonomy is not sensitive
create policy "read skills"      on public.skills           for select to authenticated using (true);
create policy "read skill edges" on public.skill_edges      for select to authenticated using (true);
create policy "read job roles"   on public.job_roles        for select to authenticated using (true);
create policy "read role skills" on public.role_skills      for select to authenticated using (true);
create policy "read course map"  on public.course_skill_map for select to authenticated using (true);

-- personal evidence and profiles follow the same visibility rule as marks
create policy "read skill evidence" on public.skill_evidence
  for select to authenticated using (public.can_view_student(student_id));
create policy "read skill state" on public.student_skill_state
  for select to authenticated using (public.can_view_student(student_id));
-- all writes go through the backend
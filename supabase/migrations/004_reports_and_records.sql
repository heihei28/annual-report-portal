create table public.research_publications (
  id bigserial primary key,
  department_id int not null references public.departments(id),
  title text not null,
  authors text,
  venue text,
  pub_type text not null default 'journal'
    check (pub_type in ('journal', 'conference', 'book_chapter')),
  indexing text,
  published_on date not null,
  created_by uuid references public.profiles(id),
  created_at timestamptz not null default now()
);

create table public.events (
  id bigserial primary key,
  department_id int not null references public.departments(id),
  name text not null,
  event_type text not null default 'workshop',
  held_on date not null,
  participants int not null default 0,
  description text,
  created_by uuid references public.profiles(id),
  created_at timestamptz not null default now()
);

create table public.achievements (
  id bigserial primary key,
  department_id int not null references public.departments(id),
  student_id uuid references public.students(id) on delete set null,
  faculty_id uuid references public.profiles(id) on delete set null,
  category text not null,
  title text not null,
  level text not null default 'college'
    check (level in ('college', 'state', 'national', 'international')),
  achieved_on date not null,
  created_by uuid references public.profiles(id),
  created_at timestamptz not null default now()
);

create table public.reports (
  id bigserial primary key,
  department_id int not null references public.departments(id),
  academic_year text not null,
  template text not null,
  title text not null,
  status text not null default 'draft' check (status in ('draft', 'submitted', 'approved')),
  created_by uuid not null references public.profiles(id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (department_id, academic_year)
);

create table public.report_sections (
  id bigserial primary key,
  report_id bigint not null references public.reports(id) on delete cascade,
  key text not null,
  content text not null default '',
  updated_by uuid references public.profiles(id),
  updated_at timestamptz not null default now(),
  unique (report_id, key)
);

create index on public.research_publications (department_id, published_on);
create index on public.events (department_id, held_on);
create index on public.achievements (department_id, achieved_on);

alter table public.research_publications enable row level security;
alter table public.events                enable row level security;
alter table public.achievements          enable row level security;
alter table public.reports               enable row level security;
alter table public.report_sections       enable row level security;

create policy "staff read publications" on public.research_publications
  for select to authenticated using (public.can_access_dept(department_id));
create policy "staff read events" on public.events
  for select to authenticated using (public.can_access_dept(department_id));
create policy "staff read achievements" on public.achievements
  for select to authenticated using (public.can_access_dept(department_id));
create policy "staff read reports" on public.reports
  for select to authenticated using (public.can_access_dept(department_id));
create policy "staff read report sections" on public.report_sections
  for select to authenticated
  using (exists (select 1 from public.reports r
                 where r.id = report_id and public.can_access_dept(r.department_id)));
-- all writes go through the backend
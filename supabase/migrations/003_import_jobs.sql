create table public.import_jobs (
  id bigserial primary key,
  user_id uuid not null references public.profiles(id),
  department_id int not null references public.departments(id),
  kind text not null check (kind in ('marks', 'attendance')),
  source text not null check (source in ('manual', 'file')),
  label text,
  filename text,
  total_rows int not null default 0,
  imported_rows int not null default 0,
  error_rows int not null default 0,
  created_at timestamptz not null default now()
);
create index on public.import_jobs (department_id, created_at desc);

alter table public.import_jobs enable row level security;
create policy "read import jobs" on public.import_jobs
  for select to authenticated
  using (user_id = auth.uid()
         or (public.app_role() in ('hod', 'admin') and public.can_access_dept(department_id)));
-- writes go through the backend only
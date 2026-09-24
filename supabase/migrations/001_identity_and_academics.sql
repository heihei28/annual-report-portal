-- =========================================================
-- 001: Identity + Academics + RLS
-- =========================================================

-- ---------- 1. Enum ----------
create type public.user_role as enum ('student', 'parent', 'faculty', 'hod', 'admin');

-- ---------- 2. Tables ----------
create table public.departments (
  id serial primary key,
  code text unique not null,
  name text not null
);

create table public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  full_name text,
  email text,
  role public.user_role not null default 'student',
  department_id int references public.departments(id),
  phone text,
  avatar_url text,
  status text not null default 'active',
  created_at timestamptz not null default now()
);

create table public.students (
  id uuid primary key references public.profiles(id) on delete cascade,
  roll_no text unique not null,
  department_id int not null references public.departments(id),
  year int not null check (year between 1 and 4),
  section text not null default 'A',
  batch text,
  advisor_id uuid references public.profiles(id)
);

create table public.faculty (
  id uuid primary key references public.profiles(id) on delete cascade,
  employee_id text unique,
  department_id int not null references public.departments(id),
  designation text
);

create table public.parent_student_link (
  parent_id uuid not null references public.profiles(id) on delete cascade,
  student_id uuid not null references public.students(id) on delete cascade,
  relation text default 'parent',
  primary key (parent_id, student_id)
);

create table public.courses (
  id serial primary key,
  code text unique not null,
  name text not null,
  department_id int not null references public.departments(id),
  semester int not null check (semester between 1 and 8),
  credits int not null default 3
);

create table public.course_offerings (
  id serial primary key,
  course_id int not null references public.courses(id) on delete cascade,
  faculty_id uuid not null references public.profiles(id),
  section text not null default 'A',
  academic_year text not null,              -- e.g. '2025-26'
  unique (course_id, section, academic_year)
);

create table public.enrollments (
  student_id uuid not null references public.students(id) on delete cascade,
  offering_id int not null references public.course_offerings(id) on delete cascade,
  primary key (student_id, offering_id)
);

create table public.assessments (
  id serial primary key,
  offering_id int not null references public.course_offerings(id) on delete cascade,
  type text not null,                       -- IA1, IA2, Assignment, Model, Semester
  name text,
  max_marks numeric not null default 100,
  weightage numeric default 0,
  held_on date
);

create table public.marks (
  id bigserial primary key,
  student_id uuid not null references public.students(id) on delete cascade,
  assessment_id int not null references public.assessments(id) on delete cascade,
  score numeric not null check (score >= 0),
  unique (student_id, assessment_id)
);

create table public.attendance (
  id bigserial primary key,
  student_id uuid not null references public.students(id) on delete cascade,
  offering_id int not null references public.course_offerings(id) on delete cascade,
  date date not null,
  status text not null check (status in ('present', 'absent', 'od')),
  unique (student_id, offering_id, date)
);

create index on public.students (department_id, year, section);
create index on public.marks (student_id);
create index on public.attendance (student_id, offering_id);
create index on public.enrollments (offering_id);

-- ---------- 3. Seed departments ----------
insert into public.departments (code, name) values
  ('CSE',  'Computer Science and Engineering'),
  ('IT',   'Information Technology'),
  ('EEE',  'Electrical and Electronics Engineering'),
  ('ECE',  'Electronics and Communication Engineering'),
  ('MECH', 'Mechanical Engineering');

-- ---------- 4. Auto-create a profile for every new auth user ----------
-- Always starts as 'student'. Roles are assigned only by admins / service role,
-- never from client-supplied metadata (prevents self-promotion to HoD).
create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
  insert into public.profiles (id, email, full_name)
  values (
    new.id,
    new.email,
    coalesce(new.raw_user_meta_data->>'full_name', split_part(new.email, '@', 1))
  );
  return new;
end;
$$;

create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();

-- ---------- 5. Helper functions (security definer = bypass RLS safely) ----------
create or replace function public.app_role()
returns public.user_role
language sql stable security definer set search_path = public
as $$ select role from public.profiles where id = auth.uid() $$;

create or replace function public.app_dept()
returns int
language sql stable security definer set search_path = public
as $$ select department_id from public.profiles where id = auth.uid() $$;

-- true if the caller is admin, or faculty/HoD of department d
create or replace function public.can_access_dept(d int)
returns boolean
language sql stable security definer set search_path = public
as $$
  select exists (
    select 1 from public.profiles p
    where p.id = auth.uid()
      and (p.role = 'admin'
           or (p.role in ('faculty', 'hod') and p.department_id = d))
  )
$$;

-- true if the caller is the student, a linked parent, or staff of the student's dept
create or replace function public.can_view_student(s uuid)
returns boolean
language sql stable security definer set search_path = public
as $$
  select exists (
    select 1 from public.students st
    where st.id = s
      and (
        st.id = auth.uid()
        or public.can_access_dept(st.department_id)
        or exists (
          select 1 from public.parent_student_link l
          where l.parent_id = auth.uid() and l.student_id = st.id
        )
      )
  )
$$;

-- true if the caller may write data for offering o
-- (the assigned faculty, the HoD of that department, or admin)
create or replace function public.can_edit_offering(o int)
returns boolean
language sql stable security definer set search_path = public
as $$
  select exists (
    select 1
    from public.course_offerings co
    join public.courses c on c.id = co.course_id
    join public.profiles p on p.id = auth.uid()
    where co.id = o
      and (p.role = 'admin'
           or co.faculty_id = p.id
           or (p.role = 'hod' and p.department_id = c.department_id))
  )
$$;

-- ---------- 6. Row Level Security ----------
alter table public.departments        enable row level security;
alter table public.profiles           enable row level security;
alter table public.students           enable row level security;
alter table public.faculty            enable row level security;
alter table public.parent_student_link enable row level security;
alter table public.courses            enable row level security;
alter table public.course_offerings   enable row level security;
alter table public.enrollments        enable row level security;
alter table public.assessments        enable row level security;
alter table public.marks              enable row level security;
alter table public.attendance         enable row level security;

-- departments / courses / offerings / assessments: not sensitive, readable when logged in
create policy "read departments" on public.departments
  for select to authenticated using (true);
create policy "read courses" on public.courses
  for select to authenticated using (true);
create policy "read offerings" on public.course_offerings
  for select to authenticated using (true);
create policy "read assessments" on public.assessments
  for select to authenticated using (true);

-- profiles: self, own dept staff, linked people, and your own advisor
create policy "read profiles" on public.profiles
  for select to authenticated
  using (
    id = auth.uid()
    or public.can_access_dept(department_id)
    or public.can_view_student(id)
    or exists (
      select 1 from public.students s
      where s.id = auth.uid() and s.advisor_id = profiles.id
    )
  );
-- No UPDATE policy on purpose: users cannot change their own role or department.
-- Profile edits will go through the backend later.

create policy "read students" on public.students
  for select to authenticated using (public.can_view_student(id));

create policy "read faculty" on public.faculty
  for select to authenticated
  using (id = auth.uid() or public.can_access_dept(department_id));

create policy "read parent links" on public.parent_student_link
  for select to authenticated
  using (parent_id = auth.uid() or public.can_view_student(student_id));

create policy "read enrollments" on public.enrollments
  for select to authenticated using (public.can_view_student(student_id));

create policy "read marks" on public.marks
  for select to authenticated using (public.can_view_student(student_id));

create policy "read attendance" on public.attendance
  for select to authenticated using (public.can_view_student(student_id));

-- writes: only staff who own the offering (or HoD / admin)
create policy "write assessments" on public.assessments
  for all to authenticated
  using (public.can_edit_offering(offering_id))
  with check (public.can_edit_offering(offering_id));

create policy "write marks" on public.marks
  for all to authenticated
  using (public.can_edit_offering((select a.offering_id from public.assessments a where a.id = assessment_id)))
  with check (public.can_edit_offering((select a.offering_id from public.assessments a where a.id = assessment_id)));

create policy "write attendance" on public.attendance
  for all to authenticated
  using (public.can_edit_offering(offering_id))
  with check (public.can_edit_offering(offering_id));
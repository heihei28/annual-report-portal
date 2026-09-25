-- =========================================================
-- 002: Alerts, actions, meetings, notifications (+ realtime)
-- =========================================================

create table public.alerts (
  id bigserial primary key,
  student_id uuid not null references public.students(id) on delete cascade,
  department_id int not null references public.departments(id),
  severity text not null check (severity in ('medium', 'high')),
  risk_score int not null,
  reasons jsonb not null default '[]',
  metrics jsonb not null default '{}',
  status text not null default 'open'
    check (status in ('open', 'actioned', 'resolved', 'dismissed')),
  assigned_to uuid references public.profiles(id),
  escalated boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
-- only one live alert per student, so re-scans never duplicate
create unique index one_active_alert_per_student
  on public.alerts (student_id) where status in ('open', 'actioned');
create index on public.alerts (department_id, status);
create index on public.alerts (assigned_to, status);

create table public.alert_actions (
  id bigserial primary key,
  alert_id bigint not null references public.alerts(id) on delete cascade,
  action_type text not null,
  taken_by uuid references public.profiles(id),
  notes text,
  created_at timestamptz not null default now()
);
create index on public.alert_actions (alert_id);

create table public.meetings (
  id bigserial primary key,
  alert_id bigint references public.alerts(id) on delete set null,
  organizer_id uuid not null references public.profiles(id),
  student_id uuid not null references public.students(id) on delete cascade,
  parent_id uuid references public.profiles(id),
  scheduled_at timestamptz not null,
  location text,
  agenda text,
  status text not null default 'pending'
    check (status in ('pending', 'accepted', 'reschedule_requested', 'completed', 'cancelled')),
  response_note text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index on public.meetings (student_id);
create index on public.meetings (organizer_id);
create index on public.meetings (parent_id);

create table public.notifications (
  id bigserial primary key,
  recipient_id uuid not null references public.profiles(id) on delete cascade,
  sender_id uuid references public.profiles(id),
  type text not null,
  title text not null,
  body text,
  link text,
  payload jsonb not null default '{}',
  read_at timestamptz,
  created_at timestamptz not null default now()
);
create index on public.notifications (recipient_id, created_at desc);

-- ---------- RLS ----------
alter table public.alerts        enable row level security;
alter table public.alert_actions enable row level security;
alter table public.meetings      enable row level security;
alter table public.notifications enable row level security;

create policy "staff read alerts" on public.alerts
  for select to authenticated using (public.can_access_dept(department_id));

create policy "staff read alert actions" on public.alert_actions
  for select to authenticated
  using (exists (select 1 from public.alerts a
                 where a.id = alert_id and public.can_access_dept(a.department_id)));

create policy "participants read meetings" on public.meetings
  for select to authenticated
  using (organizer_id = auth.uid() or student_id = auth.uid() or parent_id = auth.uid());

create policy "read own notifications" on public.notifications
  for select to authenticated using (recipient_id = auth.uid());

create policy "mark own notifications read" on public.notifications
  for update to authenticated
  using (recipient_id = auth.uid()) with check (recipient_id = auth.uid());

-- users may change ONLY read_at on their notifications
revoke update on public.notifications from authenticated;
grant update (read_at) on public.notifications to authenticated;

-- All other writes (alerts, actions, meetings, new notifications) go through the backend only.

-- ---------- Realtime ----------
alter publication supabase_realtime add table public.notifications, public.meetings;
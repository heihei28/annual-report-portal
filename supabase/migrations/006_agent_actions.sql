create table public.agent_actions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles(id) on delete cascade,
  kind text not null default 'write' check (kind in ('read', 'write')),
  tool text not null,
  args jsonb not null default '{}',
  summary text not null default '',
  details jsonb not null default '[]',
  status text not null default 'pending'
    check (status in ('pending', 'executed', 'cancelled', 'failed')),
  result text,
  created_at timestamptz not null default now(),
  decided_at timestamptz
);
create index on public.agent_actions (user_id, created_at desc);

alter table public.agent_actions enable row level security;
create policy "read own agent actions" on public.agent_actions
  for select to authenticated using (user_id = auth.uid());
-- writes go through the backend only
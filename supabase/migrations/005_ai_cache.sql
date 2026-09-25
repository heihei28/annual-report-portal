create table public.ai_cache (
  key text primary key,
  kind text not null,
  content text not null,
  created_at timestamptz not null default now()
);
-- RLS on with no policies: only the backend (service role) can read or write it.
alter table public.ai_cache enable row level security;
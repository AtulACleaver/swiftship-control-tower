create table public.replays (
    workspace uuid not null,
    record_id text not null check (record_id in ('ORD-1061', 'EV-BAD', 'INV-BAD')),
    correction text not null check (length(correction) between 1 and 32),
    replayed_at timestamptz not null default now(),
    primary key (workspace, record_id)
);

alter table public.replays enable row level security;
revoke all on public.replays from public, anon, authenticated, service_role;
grant select, insert on public.replays to service_role;


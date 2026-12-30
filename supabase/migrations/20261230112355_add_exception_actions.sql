create table public.exception_actions (
    workspace uuid not null,
    order_id text not null,
    kind text not null,
    source_id text not null,
    version integer not null check (version between 1 and 3),
    action text not null check (action in ('Approve Dispute', 'Escalate', 'Mark Resolved')),
    previous_status text not null check (previous_status in ('Open', 'Approved', 'Escalated')),
    note text not null default '' check (length(note) <= 200),
    cents bigint not null check (cents >= 0),
    created_at timestamptz not null default now(),
    primary key (workspace, order_id, kind, source_id, version),
    unique (workspace, order_id, kind, source_id, action),
    check (action <> 'Approve Dispute' or kind = 'Billing overcharge')
);

alter table public.exception_actions enable row level security;
revoke all on public.exception_actions from public, anon, authenticated, service_role;
grant select, insert on public.exception_actions to service_role;


alter table public.exception_actions
    add column outcome text not null default '',
    add column amount_cents bigint not null default 0,
    add constraint valid_resolution check (
        (outcome = '' and amount_cents = 0)
        or (action = 'Mark Resolved' and (
            (outcome in ('Refund received', 'Credit note received', 'Payment prevented')
                and kind in ('Billing overcharge', 'Orphan or conflict')
                and amount_cents between 1 and cents and length(trim(note)) > 0)
            or (outcome in ('Valid charge confirmed', 'Loss accepted', 'Operational issue resolved')
                and amount_cents = 0)
        ))
    );

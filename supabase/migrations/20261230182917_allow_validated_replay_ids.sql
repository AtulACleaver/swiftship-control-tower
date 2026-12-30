alter table public.replays
    drop constraint replays_record_id_check,
    add constraint replays_record_id_check check (length(trim(record_id)) between 1 and 100);

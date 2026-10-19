-- Optional cloud migration for per-user encrypted connections and meeting boards.
-- Existing rows and policies are preserved. Apply after 202610030001_cicada.sql.
begin;
alter table public.cicada_records drop constraint cicada_records_kind_check;
alter table public.cicada_records add constraint cicada_records_kind_check
 check (kind in ('course','lesson','document','page','content','phrase','meeting','transcript','report','profile','log','model_connection','whiteboard','whiteboard_image'));
alter table public.cicada_records add constraint cicada_board_parent_check
 check (kind not in ('whiteboard','whiteboard_image') or (meeting_id is not null and course_id is not null));
alter table public.cicada_records add constraint cicada_connection_secret_check
 check (kind <> 'model_connection' or (not (payload ? 'api_key') and jsonb_typeof(payload->'encrypted_key')='string'));
create unique index cicada_connection_owner on public.cicada_records(user_id) where kind='model_connection';
create unique index cicada_board_meeting on public.cicada_records(meeting_id,user_id) where kind='whiteboard';
-- Existing parent validation, same-owner foreign keys and RLS apply to new kinds.
commit;

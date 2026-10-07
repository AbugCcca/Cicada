-- Optional starter course for an existing Supabase Auth user.
-- Does not fabricate a parsed document or generated AI output. Upload the
-- original examples/market-research.pdf through the application afterwards.
-- Run as migration owner/service role: select public.seed_cicada_example('USER_UUID');
create or replace function public.seed_cicada_example(p_user_id uuid)
returns text language plpgsql security invoker set search_path=public as $$
declare course_id text := md5(p_user_id::text||':cicada-course')::uuid::text;
declare lesson_id text := md5(p_user_id::text||':cicada-lesson')::uuid::text;
begin
  if not exists(select 1 from auth.users where id=p_user_id) then raise exception 'Create the Auth user first'; end if;
  insert into public.cicada_records(id,user_id,kind,payload)
  values(course_id,p_user_id,'course',jsonb_build_object('id',course_id,'title','Market Research Foundations',
    'code','MRKT 201','description','Campus Cafe Insights: research design, sampling and cautious evidence.',
    'project',jsonb_build_object('goal','Investigate factors associated with campus cafe satisfaction.',
      'deadline','2026-10-16','student','Survey design and five-person pilot plan','Maya','Data analysis','Leo','Presentation')))
  on conflict(id) do nothing;
  insert into public.cicada_records(id,user_id,kind,payload)
  values(lesson_id,p_user_id,'lesson',jsonb_build_object('id',lesson_id,'course_id',course_id,
    'title','Lesson 01: From a question to evidence')) on conflict(id) do nothing;
  return course_id;
end $$;
revoke all on function public.seed_cicada_example(uuid) from public,anon,authenticated;
grant execute on function public.seed_cicada_example(uuid) to service_role;


-- Cicada v1. Apply to a Supabase PostgreSQL project as its migration owner.
-- Adapter contract: backend/schema.md. No credentials are embedded here.
begin;

create schema if not exists extensions;
create extension if not exists vector with schema extensions;
create extension if not exists pgmq;

create table public.cicada_records (
  id text primary key check (id ~ '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'),
  user_id uuid not null references auth.users(id) on delete cascade,
  kind text not null check (kind in ('course','lesson','document','page','content','phrase','meeting','transcript','report','profile','log')),
  payload jsonb not null check (jsonb_typeof(payload) = 'object'),
  created_at timestamptz not null default now(),
  -- Generated relational pointers let the REST adapter write a single payload
  -- while the database enforces same-owner references and cascading cleanup.
  course_id text generated always as (nullif(payload->>'course_id','')) stored,
  lesson_id text generated always as (nullif(payload->>'lesson_id','')) stored,
  document_id text generated always as (nullif(payload->>'document_id','')) stored,
  meeting_id text generated always as (nullif(payload->>'meeting_id','')) stored,
  unique (id,user_id),
  foreign key (course_id,user_id) references public.cicada_records(id,user_id) on delete cascade,
  foreign key (lesson_id,user_id) references public.cicada_records(id,user_id) on delete cascade,
  foreign key (document_id,user_id) references public.cicada_records(id,user_id) on delete cascade,
  foreign key (meeting_id,user_id) references public.cicada_records(id,user_id) on delete cascade,
  check (payload->>'id' = id)
);
create index cicada_records_owner_kind on public.cicada_records(user_id,kind,created_at);
create index cicada_records_course on public.cicada_records(course_id,user_id);
create index cicada_records_document on public.cicada_records(document_id,user_id);
create index cicada_records_meeting on public.cicada_records(meeting_id,user_id);
create unique index cicada_profile_owner on public.cicada_records(user_id) where kind='profile';
create unique index cicada_content_document on public.cicada_records(document_id) where kind='content';
create unique index cicada_page_document_number on public.cicada_records(document_id,(payload->>'page')) where kind='page';

-- Extract nested citation IDs, including meeting turns and feedback issues.
create function public.cicada_source_ids(value jsonb)
returns setof text language plpgsql immutable set search_path=public as $$
declare item jsonb; pair record;
begin
  if jsonb_typeof(value)='object' then
    for pair in select * from jsonb_each(value) loop
      if pair.key='source_ids' and jsonb_typeof(pair.value)='array' then
        return query select jsonb_array_elements_text(pair.value);
      else
        return query select * from public.cicada_source_ids(pair.value);
      end if;
    end loop;
  elsif jsonb_typeof(value)='array' then
    for item in select * from jsonb_array_elements(value) loop
      return query select * from public.cicada_source_ids(item);
    end loop;
  end if;
end $$;

create function public.validate_cicada_record()
returns trigger language plpgsql set search_path=public as $$
declare parent record; pointer text; expected text; source_id text; doc_id text;
begin
  if tg_op='UPDATE' and (old.id<>new.id or old.user_id<>new.user_id or old.kind<>new.kind) then
    raise exception 'Resource identity and owner are immutable';
  end if;
  if new.payload->>'id' is distinct from new.id then
    raise exception 'Payload ID must match resource ID';
  end if;
  if new.kind='profile' and new.id<>new.user_id::text then
    raise exception 'Profile ID must equal its owner';
  end if;
  if new.kind in ('lesson','document','phrase','meeting') and nullif(new.payload->>'course_id','') is null then
    raise exception 'Course reference required';
  end if;
  if new.kind in ('page','content') and nullif(new.payload->>'document_id','') is null then
    raise exception 'Document reference required';
  end if;
  if new.kind in ('transcript','report') and nullif(new.payload->>'meeting_id','') is null then
    raise exception 'Meeting reference required';
  end if;
  foreach pointer in array array['course_id','lesson_id','document_id','meeting_id'] loop
    if nullif(new.payload->>pointer,'') is not null then
      expected := case pointer when 'course_id' then 'course' when 'lesson_id' then 'lesson' when 'document_id' then 'document' else 'meeting' end;
      select * into parent from public.cicada_records
        where id=new.payload->>pointer and user_id=new.user_id and kind=expected;
      if not found then raise exception 'Invalid or inaccessible %',pointer; end if;
      if pointer<>'course_id' and new.payload ? 'course_id' and parent.payload ? 'course_id'
         and parent.payload->>'course_id' is distinct from new.payload->>'course_id' then
        raise exception 'Cross-course parent reference';
      end if;
    end if;
  end loop;
  if new.payload ? 'document_ids' then
    if jsonb_typeof(new.payload->'document_ids')<>'array' then raise exception 'Invalid document_ids'; end if;
    for doc_id in select jsonb_array_elements_text(new.payload->'document_ids') loop
      if not exists(select 1 from public.cicada_records d where d.id=doc_id and d.user_id=new.user_id and d.kind='document'
        and (not(new.payload ? 'course_id') or d.payload->>'course_id'=new.payload->>'course_id')) then
        raise exception 'Invalid or inaccessible document reference';
      end if;
    end loop;
  end if;
  for source_id in select * from public.cicada_source_ids(new.payload) loop
    if not exists(select 1 from public.cicada_records p where p.id=source_id and p.user_id=new.user_id and p.kind='page'
      and (not(new.payload ? 'course_id') or p.payload->>'course_id'=new.payload->>'course_id')) then
      raise exception 'Invalid or inaccessible source reference';
    end if;
  end loop;
  return new;
end $$;
create trigger validate_cicada_record before insert or update on public.cicada_records
  for each row execute function public.validate_cicada_record();

-- Removing a PDF page must also remove old citation IDs in saved artifacts.
create function public.cicada_remove_source(value jsonb, source_id text)
returns jsonb language plpgsql immutable set search_path=public as $$
declare result jsonb; pair record; item jsonb;
begin
  if jsonb_typeof(value)='object' then
    result := '{}'::jsonb;
    for pair in select * from jsonb_each(value) loop
      if pair.key='source_ids' and jsonb_typeof(pair.value)='array' then
        result := result || jsonb_build_object(pair.key,coalesce((select jsonb_agg(v) from jsonb_array_elements(pair.value) v where v<>to_jsonb(source_id)),'[]'::jsonb));
      else
        result := result || jsonb_build_object(pair.key,public.cicada_remove_source(pair.value,source_id));
      end if;
    end loop;
    return result;
  elsif jsonb_typeof(value)='array' then
    result := '[]'::jsonb;
    for item in select * from jsonb_array_elements(value) loop
      result := result || jsonb_build_array(public.cicada_remove_source(item,source_id));
    end loop;
    return result;
  end if;
  return value;
end $$;

create function public.cleanup_cicada_record()
returns trigger language plpgsql set search_path=public as $$
begin
  if old.kind='document' then
    delete from public.cicada_records where user_id=old.user_id and kind='phrase'
      and coalesce(payload->'document_ids','[]'::jsonb) ? old.id;
  elsif old.kind='page' then
    update public.cicada_records r set payload=public.cicada_remove_source(r.payload,old.id)
      where r.user_id=old.user_id
        -- Cascaded rows whose parent has already been deleted will disappear;
        -- do not update them through the parent-validation trigger.
        and (r.course_id is null or exists(select 1 from public.cicada_records p where p.id=r.course_id and p.user_id=r.user_id))
        and (r.document_id is null or exists(select 1 from public.cicada_records p where p.id=r.document_id and p.user_id=r.user_id))
        and (r.meeting_id is null or exists(select 1 from public.cicada_records p where p.id=r.meeting_id and p.user_id=r.user_id))
        and exists(select 1 from public.cicada_source_ids(r.payload) s where s=old.id);
  end if;
  return old;
end $$;
create trigger cleanup_cicada_record before delete on public.cicada_records
  for each row execute function public.cleanup_cicada_record();

alter table public.cicada_records enable row level security;
create policy cicada_record_owner on public.cicada_records for all to authenticated
  using (user_id=(select auth.uid())) with check (user_id=(select auth.uid()));
grant select,insert,update,delete on public.cicada_records to authenticated,service_role;
revoke all on public.cicada_records from anon;

create table public.cicada_chunks (
  id text primary key,
  user_id uuid not null references auth.users(id) on delete cascade,
  course_id text not null,
  document_id text not null,
  page integer not null check (page>0),
  section text not null default '',
  content text not null,
  embedding extensions.vector(1536) not null,
  foreign key (id,user_id) references public.cicada_records(id,user_id) on delete cascade,
  foreign key (course_id,user_id) references public.cicada_records(id,user_id) on delete cascade,
  foreign key (document_id,user_id) references public.cicada_records(id,user_id) on delete cascade,
  unique(document_id,page)
);
create index cicada_chunks_owner_course on public.cicada_chunks(user_id,course_id);
create index cicada_chunks_embedding on public.cicada_chunks using hnsw (embedding extensions.vector_cosine_ops);
create function public.validate_cicada_chunk()
returns trigger language plpgsql set search_path=public as $$
begin
  if not exists(select 1 from public.cicada_records p where p.id=new.id and p.user_id=new.user_id and p.kind='page'
    and p.payload->>'course_id'=new.course_id and p.payload->>'document_id'=new.document_id and (p.payload->>'page')::integer=new.page) then
    raise exception 'Chunk must map to an accessible course PDF page';
  end if;
  return new;
end $$;
create trigger validate_cicada_chunk before insert or update on public.cicada_chunks
  for each row execute function public.validate_cicada_chunk();
alter table public.cicada_chunks enable row level security;
create policy cicada_chunk_owner on public.cicada_chunks for all to authenticated
  using(user_id=(select auth.uid())) with check(user_id=(select auth.uid()));
grant select,insert,update,delete on public.cicada_chunks to authenticated,service_role;
revoke all on public.cicada_chunks from anon;

create function public.match_cicada_chunks(query_embedding extensions.vector(1536),p_course_id text,match_count integer default 6)
returns table(id text,document_id text,page integer,section text,content text,similarity double precision)
language sql stable security invoker set search_path=public,extensions as $$
  select ch.id,ch.document_id,ch.page,ch.section,ch.content,
    1-(ch.embedding operator(extensions.<=>) query_embedding) as similarity
  from public.cicada_chunks ch
  join public.cicada_records co on co.id=ch.course_id and co.user_id=ch.user_id and co.kind='course'
  join public.cicada_records doc on doc.id=ch.document_id and doc.user_id=ch.user_id and doc.kind='document'
  where ch.user_id=(select auth.uid()) and ch.course_id=p_course_id
  order by ch.embedding operator(extensions.<=>) query_embedding
  limit greatest(1,least(coalesce(match_count,6),20));
$$;
revoke all on function public.match_cicada_chunks(extensions.vector,text,integer) from public,anon;
grant execute on function public.match_cicada_chunks(extensions.vector,text,integer) to authenticated;

select pgmq.create('cicada_documents');
alter table pgmq.q_cicada_documents enable row level security;
alter table pgmq.a_cicada_documents enable row level security;
revoke all on all tables in schema pgmq from anon,authenticated;
revoke usage on schema pgmq from public,anon,authenticated;
create function public.enqueue_cicada_document(p_document_id text)
returns bigint language plpgsql security definer set search_path=public as $$
declare document_row record; existing_message bigint; message_id bigint;
begin
  select * into document_row from public.cicada_records where id=p_document_id and kind='document' and user_id=auth.uid() for update;
  if not found then raise exception 'Document not found or inaccessible'; end if;
  select msg_id into existing_message from pgmq.q_cicada_documents
    where message->>'document_id'=p_document_id and message->>'user_id'=auth.uid()::text limit 1;
  if existing_message is not null then return existing_message; end if;
  select pgmq.send('cicada_documents',jsonb_build_object('document_id',p_document_id,'user_id',auth.uid())) into message_id;
  return message_id;
end $$;
create function public.read_cicada_document(p_visibility_seconds integer default 300)
returns table(msg_id bigint,read_ct integer,message jsonb)
language sql security definer set search_path=public as $$
  select q.msg_id,q.read_ct,q.message from pgmq.read('cicada_documents',greatest(30,least(p_visibility_seconds,3600)),1) q;
$$;
create function public.archive_cicada_document(p_message_id bigint)
returns boolean language sql security definer set search_path=public as $$
  select pgmq.archive('cicada_documents',p_message_id);
$$;
create function public.renew_cicada_document(p_message_id bigint,p_visibility_seconds integer default 300)
returns boolean language sql security definer set search_path=public as $$
  select exists(select 1 from pgmq.set_vt('cicada_documents',p_message_id,greatest(30,least(p_visibility_seconds,3600))));
$$;
revoke all on function public.enqueue_cicada_document(text) from public,anon;
grant execute on function public.enqueue_cicada_document(text) to authenticated;
revoke all on function public.read_cicada_document(integer),public.archive_cicada_document(bigint),public.renew_cicada_document(bigint,integer) from public,anon,authenticated;
grant execute on function public.read_cicada_document(integer),public.archive_cicada_document(bigint),public.renew_cicada_document(bigint,integer) to service_role;

insert into storage.buckets(id,name,public,file_size_limit,allowed_mime_types)
values('cicada-private','cicada-private',false,26214400,array['application/pdf','audio/mpeg','application/json'])
on conflict(id) do update set public=false,file_size_limit=excluded.file_size_limit,allowed_mime_types=excluded.allowed_mime_types;
create policy cicada_private_owner_select on storage.objects for select to authenticated
  using(bucket_id='cicada-private' and (storage.foldername(name))[1]=(select auth.uid()::text));
create policy cicada_private_owner_insert on storage.objects for insert to authenticated
  with check(bucket_id='cicada-private' and (storage.foldername(name))[1]=(select auth.uid()::text));
create policy cicada_private_owner_update on storage.objects for update to authenticated
  using(bucket_id='cicada-private' and (storage.foldername(name))[1]=(select auth.uid()::text))
  with check(bucket_id='cicada-private' and (storage.foldername(name))[1]=(select auth.uid()::text));
create policy cicada_private_owner_delete on storage.objects for delete to authenticated
  using(bucket_id='cicada-private' and (storage.foldername(name))[1]=(select auth.uid()::text));

commit;

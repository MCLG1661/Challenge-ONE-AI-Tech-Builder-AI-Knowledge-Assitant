-- Development only. Persist extracted text, not original file bytes.
begin;
alter table public.ka_documents add column extracted_bytes bigint not null default 0
  check (extracted_bytes between 0 and 1000000);
alter table public.ka_queries drop constraint ka_queries_status_check;
alter table public.ka_queries add constraint ka_queries_status_check
  check (status in ('reserved','success','error','local_only'));
alter table public.ka_queries add column source_refs jsonb not null default '[]'::jsonb;
create index ka_usage_query_period on public.ka_usage_events(account_id,event_type,created_at);

-- Per-account transaction lock serializes uploads, reservations and administrative
-- status changes. All subsequent checks happen after acquiring the lock.
create function ka_private.lock_workspace(aid uuid)
returns void language plpgsql security definer set search_path=''
as $$
begin
  if ka_private.verified_user() is null then
    raise exception 'access_denied' using errcode='42501';
  end if;
  -- Reject foreign IDs before locking to avoid cross-tenant resource contention.
  if not exists(select 1 from public.ka_memberships
      where account_id=aid and user_id=ka_private.verified_user()) then
    raise exception 'access_denied' using errcode='42501';
  end if;
  perform 1 from public.ka_accounts where id=aid for update;
  if not ka_private.can_read_account(aid) then
    raise exception 'access_denied' using errcode='42501';
  end if;
end;
$$;
revoke all on function ka_private.lock_workspace(uuid) from public,anon,authenticated;

-- Limits are provisional technical thresholds, not advertised commercial plans.
-- Count attempted queries across the subscription's actual period, not calendar month.
create function ka_private.workspace_usage(aid uuid)
returns jsonb language plpgsql security definer set search_path=''
as $$
declare result jsonb;
begin
  if not ka_private.can_read_account(aid) then raise exception 'access_denied' using errcode='42501'; end if;
  select jsonb_build_object(
    'queries_used',coalesce((select sum(u.units) from public.ka_usage_events u
        where u.account_id=aid and u.event_type='query' and u.created_at>=s.current_period_start
          and u.created_at<s.current_period_end),0),
    'queries_limit',p.monthly_queries,
    'documents_used',(select count(*) from public.ka_documents d where d.account_id=aid and d.status<>'deleted'),
    'documents_limit',p.max_documents,
    'bytes_used',coalesce((select sum(greatest(d.bytes,d.extracted_bytes)) from public.ka_documents d
        where d.account_id=aid and d.status<>'deleted'),0),
    'bytes_limit',p.max_storage_bytes,
    'chunks_used',(select count(*) from public.ka_document_chunks c join public.ka_documents d
        on (d.account_id,d.id)=(c.account_id,c.document_id) where c.account_id=aid and d.status='ready'),
    'chunks_limit',180)
  into result from public.ka_subscriptions s join public.ka_plans p on p.code=s.plan_code
    where s.account_id=aid;
  if result is null then raise exception 'access_denied' using errcode='42501'; end if;
  return result;
end;
$$;

-- Store only extracted text. File hash and source_bytes describe the uploaded
-- input; they are not trusted as a measure of database storage consumption.
create function ka_private.workspace_add(aid uuid, doc_name text, doc_hash text,
  source_bytes bigint, chunks jsonb)
returns jsonb language plpgsql security definer set search_path=''
as $$
declare did uuid;
        count_chunks integer;
        total_bytes bigint;
        existing_bytes bigint;
        usage jsonb;
begin
  perform ka_private.lock_workspace(aid);
  if doc_name is null or char_length(doc_name) not between 1 and 255
    or doc_name ~ '[[:cntrl:]/\\]'
    or doc_name !~* '\.(pdf|docx|txt|md)$'
    or doc_hash is null or doc_hash !~ '^[0-9a-f]{64}$'
    or source_bytes is null or source_bytes not between 1 and 5000000
    or chunks is null or jsonb_typeof(chunks)<>'array' then
    raise exception 'invalid_document' using errcode='22023';
  end if;
  count_chunks:=jsonb_array_length(chunks);
  if count_chunks not between 1 and 180 or octet_length(chunks::text)>1000000 then
    raise exception 'invalid_chunks' using errcode='22023';
  end if;
  -- Enforce structure, text/page bounds and true serialized payload size.
  if exists(select 1 from jsonb_array_elements(chunks) x
    where jsonb_typeof(x)<>'object'
      or not (x ? 'content') or jsonb_typeof(x->'content')<>'string'
      or char_length(trim(x->>'content')) not between 1 and 8000
      or not (x ? 'page')
      or (x->'page'<>'null'::jsonb
          and (jsonb_typeof(x->'page')<>'number' or x->>'page' !~ '^[1-9][0-9]{0,2}$')))
    then raise exception 'invalid_chunks' using errcode='22023'; end if;
  if exists(select 1 from jsonb_array_elements(chunks) x
    where x->'page'<>'null'::jsonb and (x->>'page')::integer>150)
    then raise exception 'invalid_page' using errcode='22023'; end if;
  select id into did from public.ka_documents
    where account_id=aid and sha256=doc_hash and status='ready';
  if found then return jsonb_build_object('id',did,'created',false); end if;
  total_bytes:=octet_length(chunks::text);
  usage:=ka_private.workspace_usage(aid);
  select coalesce(sum(extracted_bytes),0) into existing_bytes from public.ka_documents
    where account_id=aid and status<>'deleted';
  if (usage->>'documents_used')::integer >= (usage->>'documents_limit')::integer
    or (usage->>'chunks_used')::integer+count_chunks>180
    or existing_bytes+total_bytes>1000000
    or (usage->>'bytes_used')::bigint+greatest(source_bytes,total_bytes)>(usage->>'bytes_limit')::bigint
  then raise exception 'document_limit' using errcode='P0001'; end if;
  did:=gen_random_uuid();
  insert into public.ka_documents(id,account_id,uploaded_by,original_name,mime_type,
    storage_path,bytes,sha256,status,extracted_bytes)
  values(did,aid,ka_private.verified_user(),doc_name,'application/octet-stream',
    aid::text||'/'||did::text,source_bytes,doc_hash,'ready',total_bytes);
  insert into public.ka_document_chunks(account_id,document_id,ordinal,page_number,content)
  select aid,did,ordinality::integer, (item->>'page')::integer,item->>'content'
  from jsonb_array_elements(chunks) with ordinality as e(item,ordinality);
  insert into public.ka_usage_events(account_id,user_id,event_type,period_start)
  values(aid,ka_private.verified_user(),'upload',current_date);
  return jsonb_build_object('id',did,'created',true);
end;
$$;

create function ka_private.workspace_library(aid uuid)
returns jsonb language plpgsql security definer set search_path=''
as $$
declare result jsonb;
begin
  if not ka_private.can_read_account(aid) then raise exception 'access_denied' using errcode='42501'; end if;
  select coalesce(jsonb_agg(jsonb_build_object('chunk_id',c.id,'document_id',d.id,
      'sha256',d.sha256,'name',d.original_name,'ordinal',c.ordinal,'page',c.page_number,'content',c.content)
      order by d.id,c.ordinal),'[]'::jsonb)
    into result from public.ka_document_chunks c join public.ka_documents d
      on (d.account_id,d.id)=(c.account_id,c.document_id)
    where c.account_id=aid and d.status='ready';
  return result;
end;
$$;

-- Count at reservation time; retries of the same UUID cannot consume more
-- or authorize another execution. Failed attempts remain charged to the quota.
create function ka_private.workspace_reserve(aid uuid, request_id uuid, query_text text)
returns boolean language plpgsql security definer set search_path=''
as $$
declare usage jsonb; existing public.ka_queries%rowtype;
begin
  perform ka_private.lock_workspace(aid);
  if request_id is null or query_text is null or char_length(trim(query_text)) not between 1 and 2000
    then raise exception 'invalid_query' using errcode='22023'; end if;
  select * into existing from public.ka_queries where id=request_id;
  if found then
    if existing.account_id=aid and existing.user_id=ka_private.verified_user() then return false; end if;
    raise exception 'invalid_request' using errcode='22023';
  end if;
  usage:=ka_private.workspace_usage(aid);
  if (usage->>'queries_used')::bigint >= (usage->>'queries_limit')::bigint
    then raise exception 'query_limit' using errcode='P0001'; end if;
  insert into public.ka_queries(id,account_id,user_id,question,status)
  values(request_id,aid,ka_private.verified_user(),trim(query_text),'reserved');
  insert into public.ka_usage_events(account_id,user_id,event_type,period_start)
  values(aid,ka_private.verified_user(),'query',current_date);
  return true;
end;
$$;

-- Validate sources by joining actual tenant-owned ready chunks. Record metadata,
-- never accept externally supplied citations/answers. Local retrieval only.
create function ka_private.workspace_finish(aid uuid, request_id uuid, chunk_ids uuid[], failed boolean)
returns jsonb language plpgsql security definer set search_path=''
as $$
declare ids uuid[]; refs jsonb; n integer;
begin
  perform ka_private.lock_workspace(aid);
  if failed is null or chunk_ids is null or cardinality(chunk_ids)>5
     or (failed and cardinality(chunk_ids)<>0)
    then raise exception 'invalid_result' using errcode='22023'; end if;
  if not exists(select 1 from public.ka_queries q where q.id=request_id and q.account_id=aid
    and q.user_id=ka_private.verified_user() and q.status='reserved') then
    raise exception 'invalid_request' using errcode='42501'; end if;
  select count(*),coalesce(array_agg(distinct d.id),'{}'::uuid[]),
    coalesce(jsonb_agg(jsonb_build_object('document_id',d.id,'chunk_id',c.id,
      'name',d.original_name,'ordinal',c.ordinal,'page',c.page_number) order by x.ord),'[]'::jsonb)
    into n,ids,refs from unnest(chunk_ids) with ordinality x(cid,ord)
    join public.ka_document_chunks c on c.id=x.cid and c.account_id=aid
    join public.ka_documents d on (d.account_id,d.id)=(c.account_id,c.document_id) and d.status='ready';
  if n<>cardinality(chunk_ids) or n<>(select count(distinct q) from unnest(chunk_ids) q) then
    raise exception 'invalid_sources' using errcode='22023'; end if;
  update public.ka_queries set source_document_ids=ids,source_refs=refs,
    status=case when failed then 'error' else 'local_only' end
    where id=request_id;
  return refs;
end;
$$;

create function ka_private.workspace_history(aid uuid, page_offset integer)
returns jsonb language plpgsql security definer set search_path=''
as $$
declare result jsonb;
begin
  if not ka_private.can_read_account(aid) then raise exception 'access_denied' using errcode='42501'; end if;
  if page_offset is null or page_offset<0 or page_offset>100000
    then raise exception 'invalid_offset' using errcode='22023'; end if;
  select coalesce(jsonb_agg(to_jsonb(q) order by q.created_at desc,q.id),'[]'::jsonb)
  into result from (
    select id,question,status,source_refs,created_at
    from public.ka_queries where account_id=aid and user_id=ka_private.verified_user()
    order by created_at desc,id limit 20 offset page_offset
  ) q;
  return result;
end;
$$;

-- Owner can remove extracted document and any history linked to it.
-- Usage events intentionally remain, without document contents.
create function ka_private.workspace_delete(aid uuid, did uuid)
returns boolean language plpgsql security definer set search_path=''
as $$
begin
  perform ka_private.lock_workspace(aid);
  if not exists(select 1 from public.ka_memberships
    where account_id=aid and user_id=ka_private.verified_user() and role='owner')
    then raise exception 'owner_required' using errcode='42501'; end if;
  if not exists(select 1 from public.ka_documents where id=did and account_id=aid) then return false; end if;
  delete from public.ka_queries where account_id=aid and did=any(source_document_ids);
  -- A separate Storage deletion workflow is required before storing originals.
  delete from public.ka_documents where id=did and account_id=aid;
  return true;
end;
$$;

revoke all on function ka_private.workspace_usage(uuid),ka_private.workspace_add(uuid,text,text,bigint,jsonb),
  ka_private.workspace_library(uuid),ka_private.workspace_reserve(uuid,uuid,text),
  ka_private.workspace_finish(uuid,uuid,uuid[],boolean),ka_private.workspace_history(uuid,integer),
  ka_private.workspace_delete(uuid,uuid) from public,anon,authenticated;
grant execute on function ka_private.workspace_usage(uuid),ka_private.workspace_add(uuid,text,text,bigint,jsonb),
  ka_private.workspace_library(uuid),ka_private.workspace_reserve(uuid,uuid,text),
  ka_private.workspace_finish(uuid,uuid,uuid[],boolean),ka_private.workspace_history(uuid,integer),
  ka_private.workspace_delete(uuid,uuid) to authenticated;

create function public.ka_workspace_usage(aid uuid) returns jsonb
language sql security invoker set search_path='' as $$ select ka_private.workspace_usage(aid) $$;
create function public.ka_workspace_add(aid uuid,doc_name text,doc_hash text,source_bytes bigint,chunks jsonb)
returns jsonb language sql security invoker set search_path=''
as $$ select ka_private.workspace_add(aid,doc_name,doc_hash,source_bytes,chunks) $$;
create function public.ka_workspace_library(aid uuid) returns jsonb
language sql security invoker set search_path='' as $$ select ka_private.workspace_library(aid) $$;
create function public.ka_workspace_reserve(aid uuid,request_id uuid,query_text text) returns boolean
language sql security invoker set search_path='' as $$ select ka_private.workspace_reserve(aid,request_id,query_text) $$;
create function public.ka_workspace_finish(aid uuid,request_id uuid,chunk_ids uuid[],failed boolean)
returns jsonb language sql security invoker set search_path=''
as $$ select ka_private.workspace_finish(aid,request_id,chunk_ids,failed) $$;
create function public.ka_workspace_history(aid uuid,page_offset integer) returns jsonb
language sql security invoker set search_path='' as $$ select ka_private.workspace_history(aid,page_offset) $$;
create function public.ka_workspace_delete(aid uuid,did uuid) returns boolean
language sql security invoker set search_path='' as $$ select ka_private.workspace_delete(aid,did) $$;

revoke all on function public.ka_workspace_usage(uuid),public.ka_workspace_add(uuid,text,text,bigint,jsonb),
  public.ka_workspace_library(uuid),public.ka_workspace_reserve(uuid,uuid,text),
  public.ka_workspace_finish(uuid,uuid,uuid[],boolean),public.ka_workspace_history(uuid,integer),
  public.ka_workspace_delete(uuid,uuid) from public,anon,authenticated;
grant execute on function public.ka_workspace_usage(uuid),public.ka_workspace_add(uuid,text,text,bigint,jsonb),
  public.ka_workspace_library(uuid),public.ka_workspace_reserve(uuid,uuid,text),
  public.ka_workspace_finish(uuid,uuid,uuid[],boolean),public.ka_workspace_history(uuid,integer),
  public.ka_workspace_delete(uuid,uuid) to authenticated;
commit;

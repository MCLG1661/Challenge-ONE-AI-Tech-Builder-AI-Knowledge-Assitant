-- Private originals, development-only. Requires Storage operation-name helpers.
-- Original object mutations must use the Storage API, never SQL DML on objects.
begin;
do $$ begin
  if not exists(select 1 from storage.buckets where id='ka-private' and not public
    and file_size_limit between 1 and 5000000) then
    raise exception 'configure private ka-private bucket with 5 MB limit first';
  end if;
  if to_regprocedure('storage.allow_only_operation(text)') is null then
    raise exception 'Storage operation helper unavailable; original upload remains disabled';
  end if;
end $$;
create table public.ka_original_settings (
  singleton boolean primary key default true check(singleton),
  enabled boolean not null default false
);
insert into public.ka_original_settings default values;
alter table public.ka_original_settings enable row level security;
revoke all on public.ka_original_settings from public,anon,authenticated;

create table public.ka_originals (
  document_id uuid primary key,
  account_id uuid not null,
  object_path text not null unique,
  uploader_id uuid not null references auth.users(id),
  state text not null default 'reserved' check(state in ('reserved','stored','deleting','deleted')),
  reserved_at timestamptz not null default now(),
  verified_bytes bigint check (verified_bytes between 1 and 5000000),
  foreign key(account_id,document_id) references public.ka_documents(account_id,id) on delete cascade,
  check (object_path ~ '^[0-9a-f-]{36}/[0-9a-f-]{36}/[0-9a-f-]{36}$')
);
alter table public.ka_originals enable row level security;
revoke all on public.ka_originals from public,anon,authenticated;
create index ka_original_account on public.ka_originals(account_id,state);

-- Select metadata only; no binary object is available through an RPC.
create function ka_private.originals_list(aid uuid)
returns jsonb language plpgsql security definer set search_path=''
as $$
declare result jsonb;
begin
 if not ka_private.can_read_account(aid) then raise exception 'access_denied' using errcode='42501'; end if;
 select coalesce(jsonb_agg(jsonb_build_object('document_id',o.document_id,'path',o.object_path,
   'state',o.state,'size',o.verified_bytes,'sha256',d.sha256,'name',d.original_name)
   order by o.document_id),'[]'::jsonb) into result
 from public.ka_originals o join public.ka_documents d on (d.account_id,d.id)=(o.account_id,o.document_id)
 where o.account_id=aid;
 return result;
end $$;

-- Reserve worst-case 5 MB per original; never trust a client-supplied size to
-- authorize storage usage. One path per document; no upsert or path reuse.
create function ka_private.original_reserve(aid uuid,did uuid)
returns jsonb language plpgsql security definer set search_path=''
as $$
declare doc public.ka_documents%rowtype; original public.ka_originals%rowtype; cap bigint;
begin
 perform ka_private.lock_workspace(aid);
 if not exists(select 1 from public.ka_original_settings where singleton and enabled)
   then raise exception 'originals_disabled' using errcode='42501'; end if;
 select * into doc from public.ka_documents where id=did and account_id=aid and status='ready';
 if not found or doc.uploaded_by<>ka_private.verified_user() or doc.bytes>5000000
   then raise exception 'access_denied' using errcode='42501'; end if;
 select * into original from public.ka_originals where document_id=did and account_id=aid;
 if found then
   if original.state not in ('reserved','stored') then raise exception 'invalid_original_state' using errcode='22023'; end if;
   return jsonb_build_object('path',original.object_path,'state',original.state);
 end if;
 select p.max_storage_bytes into cap from public.ka_subscriptions s
   join public.ka_plans p on p.code=s.plan_code where s.account_id=aid;
 if (select count(*)*5000000::bigint from public.ka_originals where account_id=aid and state<>'deleted')
     +5000000>cap then raise exception 'original_storage_limit' using errcode='P0001'; end if;
 insert into public.ka_originals(document_id,account_id,object_path,uploader_id)
 values(did,aid,aid::text||'/'||did::text||'/'||gen_random_uuid()::text,ka_private.verified_user())
 returning * into original;
 return jsonb_build_object('path',original.object_path,'state',original.state);
end $$;

-- Provider-owned metadata is only READ here. App independently hashes the
-- authenticated download; DB checks actual reported size and owner, not hash.
create function ka_private.original_confirm(aid uuid,did uuid)
returns boolean language plpgsql security definer set search_path=''
as $$
declare original public.ka_originals%rowtype; sz text; expected bigint;
begin
 perform ka_private.lock_workspace(aid);
 if not exists(select 1 from public.ka_original_settings where singleton and enabled)
   then raise exception 'originals_disabled' using errcode='42501'; end if;
 select * into original from public.ka_originals where document_id=did and account_id=aid;
 if not found or original.uploader_id<>ka_private.verified_user() or original.state not in ('reserved','stored')
   then raise exception 'access_denied' using errcode='42501'; end if;
 select bytes into expected from public.ka_documents where id=did and account_id=aid;
 select metadata->>'size' into sz from storage.objects where bucket_id='ka-private'
   and name=original.object_path and owner_id::text=original.uploader_id::text;
 if sz is null or sz!~'^[1-9][0-9]{0,6}$'
   then raise exception 'object_size_unverified' using errcode='22023'; end if;
 if sz::bigint<>expected or sz::bigint>5000000
   then raise exception 'object_size_mismatch' using errcode='22023'; end if;
 update public.ka_originals set state='stored',verified_bytes=sz::bigint where document_id=did;
 return true;
end $$;

create function ka_private.original_begin_delete(aid uuid,did uuid)
returns text language plpgsql security definer set search_path=''
as $$
declare original public.ka_originals%rowtype;
begin
 perform ka_private.lock_workspace(aid);
 if not exists(select 1 from public.ka_memberships where account_id=aid and user_id=ka_private.verified_user()
    and role='owner') then raise exception 'owner_required' using errcode='42501'; end if;
 select * into original from public.ka_originals where account_id=aid and document_id=did;
 if not found or original.state='deleted' then return null; end if;
 -- Delay cancellation of uncertain in-flight reservations. No signed upload URLs.
 if original.state='reserved' and original.reserved_at>now()-interval '30 minutes'
   then raise exception 'reservation_pending' using errcode='P0001'; end if;
 update public.ka_originals set state='deleting' where document_id=did;
 return original.object_path;
end $$;
create function ka_private.original_complete_delete(aid uuid,did uuid)
returns boolean language plpgsql security definer set search_path=''
as $$
declare original public.ka_originals%rowtype;
begin
 perform ka_private.lock_workspace(aid);
 if not exists(select 1 from public.ka_memberships where account_id=aid and user_id=ka_private.verified_user()
    and role='owner') then raise exception 'owner_required' using errcode='42501'; end if;
 select * into original from public.ka_originals where account_id=aid and document_id=did;
 if not found or original.state not in ('deleting','deleted')
   then raise exception 'invalid_original_state' using errcode='22023'; end if;
 if exists(select 1 from storage.objects where bucket_id='ka-private' and name=original.object_path)
   then raise exception 'object_still_present' using errcode='22023'; end if;
 update public.ka_originals set state='deleted',verified_bytes=null where document_id=did;
 return true;
end $$;

-- Prevent legacy text deletion from bypassing object deletion. Do not remove
-- storage.objects rows using SQL. The same account lock covers both paths.
create or replace function ka_private.workspace_delete(aid uuid,did uuid)
returns boolean language plpgsql security definer set search_path=''
as $$
begin
 perform ka_private.lock_workspace(aid);
 if not exists(select 1 from public.ka_memberships
     where account_id=aid and user_id=ka_private.verified_user() and role='owner')
   then raise exception 'owner_required' using errcode='42501'; end if;
 if not exists(select 1 from public.ka_documents where id=did and account_id=aid) then return false; end if;
 if exists(select 1 from public.ka_originals o where o.document_id=did and o.account_id=aid
      and (o.state<>'deleted' or exists(select 1 from storage.objects where bucket_id='ka-private' and name=o.object_path)))
   then raise exception 'delete_original_first' using errcode='22023'; end if;
 delete from public.ka_queries where account_id=aid and did=any(source_document_ids);
 delete from public.ka_documents where id=did and account_id=aid;
 return true;
end $$;

-- The authenticated user is checked for every Storage operation. The definer
-- can inspect private reservation metadata, but never grants access to other paths.
create function ka_private.original_policy(path text, op text)
returns boolean language plpgsql security definer set search_path=''
as $$
declare o public.ka_originals%rowtype; uid uuid:=ka_private.verified_user();
begin
 if uid is null then return false; end if;
 select * into o from public.ka_originals where object_path=path;
 if not found or not ka_private.can_read_account(o.account_id) then return false; end if;
 if op='upload' then
   -- Serialize metadata-policy evaluation against account state transitions.
   perform 1 from public.ka_accounts where id=o.account_id for update;
   select * into o from public.ka_originals where object_path=path;
   return found and ka_private.can_read_account(o.account_id) and o.state='reserved'
      and o.uploader_id=uid and exists(select 1 from public.ka_original_settings where singleton and enabled);
 elsif op='download' then
   return exists(select 1 from public.ka_original_settings where singleton and enabled)
      and (o.state='stored' or (o.state='reserved' and o.uploader_id=uid));
 elsif op='delete' then
   return o.state='deleting' and exists(select 1 from public.ka_memberships
      where account_id=o.account_id and user_id=uid and role='owner');
 end if;
 return false;
end $$;

revoke all on function ka_private.originals_list(uuid),ka_private.original_reserve(uuid,uuid),
 ka_private.original_confirm(uuid,uuid),ka_private.original_begin_delete(uuid,uuid),
 ka_private.original_complete_delete(uuid,uuid),ka_private.original_policy(text,text) from public,anon,authenticated;
grant execute on function ka_private.originals_list(uuid),ka_private.original_reserve(uuid,uuid),
 ka_private.original_confirm(uuid,uuid),ka_private.original_begin_delete(uuid,uuid),
 ka_private.original_complete_delete(uuid,uuid),ka_private.original_policy(text,text) to authenticated;

-- Restrict operation type as well as path: no signed URLs, list, copy, move,
-- upsert or overwrite. Dedicated project must have no broad overlapping policies.
create policy ka_original_upload on storage.objects for insert to authenticated
with check(bucket_id='ka-private' and storage.allow_only_operation('storage.object.upload')
  and ka_private.original_policy(name,'upload'));
create policy ka_original_download on storage.objects for select to authenticated
using(bucket_id='ka-private' and (
  (storage.allow_only_operation('storage.object.get_authenticated') and ka_private.original_policy(name,'download'))
  or (storage.allow_only_operation('storage.object.delete_many') and ka_private.original_policy(name,'delete'))));
create policy ka_original_delete on storage.objects for delete to authenticated
using(bucket_id='ka-private' and storage.allow_only_operation('storage.object.delete_many')
  and ka_private.original_policy(name,'delete'));

create function public.ka_originals_list(aid uuid) returns jsonb
language sql security invoker set search_path='' as $$select ka_private.originals_list(aid)$$;
create function public.ka_original_reserve(aid uuid,did uuid) returns jsonb
language sql security invoker set search_path='' as $$select ka_private.original_reserve(aid,did)$$;
create function public.ka_original_confirm(aid uuid,did uuid) returns boolean
language sql security invoker set search_path='' as $$select ka_private.original_confirm(aid,did)$$;
create function public.ka_original_begin_delete(aid uuid,did uuid) returns text
language sql security invoker set search_path='' as $$select ka_private.original_begin_delete(aid,did)$$;
create function public.ka_original_complete_delete(aid uuid,did uuid) returns boolean
language sql security invoker set search_path='' as $$select ka_private.original_complete_delete(aid,did)$$;
revoke all on function public.ka_originals_list(uuid),public.ka_original_reserve(uuid,uuid),
 public.ka_original_confirm(uuid,uuid),public.ka_original_begin_delete(uuid,uuid),
 public.ka_original_complete_delete(uuid,uuid) from public,anon,authenticated;
grant execute on function public.ka_originals_list(uuid),public.ka_original_reserve(uuid,uuid),
 public.ka_original_confirm(uuid,uuid),public.ka_original_begin_delete(uuid,uuid),
 public.ka_original_complete_delete(uuid,uuid) to authenticated;
commit;

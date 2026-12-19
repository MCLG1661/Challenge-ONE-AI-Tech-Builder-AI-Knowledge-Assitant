\set ON_ERROR_STOP on
-- Disposable PostgreSQL CI fixture, NOT a Supabase migration.
-- Models the required Auth/Storage schema and JWT uid function only.
create role anon nologin;
create role authenticated nologin;
create schema auth;
create schema storage;
create table auth.users(id uuid primary key, email_confirmed_at timestamptz);
create function auth.uid() returns uuid language sql stable as $$
  select nullif(current_setting('request.jwt.claim.sub',true),'')::uuid
$$;
grant usage on schema auth to anon, authenticated;
grant execute on function auth.uid() to anon,authenticated;
create function auth.jwt() returns jsonb language sql stable as $$
 select coalesce(nullif(current_setting('request.jwt.claims',true),'')::jsonb,'{}'::jsonb)
$$;
grant execute on function auth.jwt() to anon,authenticated;
create table storage.buckets(id text primary key,name text not null,public boolean not null,file_size_limit bigint);
-- Minimal Storage metadata + operation-helper fixture; NOT live Storage service.
create table storage.objects(bucket_id text not null,name text not null,owner_id text,metadata jsonb,
 primary key(bucket_id,name));
alter table storage.objects enable row level security;
grant usage on schema storage to authenticated;
grant select,insert,update,delete on storage.objects to authenticated;
create function storage.allow_only_operation(op text) returns boolean language sql stable as $$
 select coalesce(current_setting('test.storage_operation',true)=op,false)
$$;
grant execute on function storage.allow_only_operation(text) to authenticated;

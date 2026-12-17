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
create table storage.buckets(id text primary key,name text not null,public boolean not null,file_size_limit bigint);

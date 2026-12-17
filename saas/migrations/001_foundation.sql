-- Prime Knowledge Assistant SaaS: foundation schema.
-- Apply only to a dedicated Supabase project. Never apply to the demo database.
begin;
create extension if not exists pgcrypto;

create table public.ka_accounts (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null references auth.users(id) on delete restrict,
  name text not null check (char_length(trim(name)) between 2 and 120),
  status text not null default 'pending' check (status in ('pending','approved','blocked')),
  created_at timestamptz not null default now()
);
create unique index ka_accounts_owner_unique on public.ka_accounts(owner_id);

create table public.ka_memberships (
  account_id uuid not null references public.ka_accounts(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  role text not null default 'member' check (role in ('owner','member')),
  created_at timestamptz not null default now(),
  primary key(account_id,user_id)
);

create table public.ka_plans (
  code text primary key,
  title text not null,
  monthly_queries integer not null check (monthly_queries >= 0),
  max_documents integer not null check (max_documents >= 0),
  max_storage_bytes bigint not null check (max_storage_bytes >= 0),
  active boolean not null default true
);
insert into public.ka_plans(code,title,monthly_queries,max_documents,max_storage_bytes)
values ('trial','Trial',30,5,25000000),('starter','Starter',100,20,100000000)
on conflict (code) do nothing;

create table public.ka_subscriptions (
  account_id uuid primary key references public.ka_accounts(id) on delete cascade,
  plan_code text not null references public.ka_plans(code),
  status text not null default 'trialing' check (status in ('trialing','active','past_due','paused','canceled','expired')),
  trial_ends_at timestamptz,
  current_period_start timestamptz,
  current_period_end timestamptz,
  provider text,
  provider_subscription_id text,
  created_at timestamptz not null default now()
);

create table public.ka_documents (
  id uuid primary key default gen_random_uuid(),
  account_id uuid not null references public.ka_accounts(id) on delete cascade,
  uploaded_by uuid not null references auth.users(id),
  original_name text not null,
  mime_type text not null,
  storage_path text not null unique,
  bytes bigint not null check (bytes between 1 and 25000000),
  sha256 text not null check (sha256 ~ '^[0-9a-f]{64}$'),
  status text not null default 'uploaded' check (status in ('uploaded','processing','ready','failed','deleted')),
  created_at timestamptz not null default now(),
  unique(account_id,sha256),
  unique(account_id,id),
  foreign key (account_id,uploaded_by) references public.ka_memberships(account_id,user_id),
  check (storage_path = account_id::text || '/' || id::text)
);
create index ka_documents_account on public.ka_documents(account_id,created_at desc);

create table public.ka_document_chunks (
  id uuid primary key default gen_random_uuid(),
  account_id uuid not null references public.ka_accounts(id) on delete cascade,
  document_id uuid not null,
  ordinal integer not null check (ordinal >= 0),
  page_number integer check (page_number is null or page_number > 0),
  content text not null,
  created_at timestamptz not null default now(),
  unique(document_id,ordinal),
  foreign key (account_id,document_id) references public.ka_documents(account_id,id) on delete cascade
);
create index ka_chunks_account on public.ka_document_chunks(account_id,document_id);

create table public.ka_queries (
  id uuid primary key default gen_random_uuid(),
  account_id uuid not null references public.ka_accounts(id) on delete cascade,
  user_id uuid not null references auth.users(id),
  question text not null,
  answer text,
  source_document_ids uuid[] not null default '{}',
  model text,
  status text not null check (status in ('success','error','local_only')),
  created_at timestamptz not null default now()
);
create index ka_queries_account_time on public.ka_queries(account_id,created_at desc);

create table public.ka_usage_events (
  id uuid primary key default gen_random_uuid(),
  account_id uuid not null references public.ka_accounts(id) on delete cascade,
  user_id uuid references auth.users(id),
  event_type text not null check (event_type in ('query','upload','generation')),
  units integer not null default 1 check (units > 0),
  period_start date not null,
  created_at timestamptz not null default now()
);
create index ka_usage_period on public.ka_usage_events(account_id,period_start,event_type);

create table public.ka_admins (
  user_id uuid primary key references auth.users(id) on delete cascade,
  created_at timestamptz not null default now()
);

-- All customer data is private by default; no broad INSERT/UPDATE/DELETE grants.
alter table public.ka_accounts enable row level security;
alter table public.ka_memberships enable row level security;
alter table public.ka_plans enable row level security;
alter table public.ka_subscriptions enable row level security;
alter table public.ka_documents enable row level security;
alter table public.ka_document_chunks enable row level security;
alter table public.ka_queries enable row level security;
alter table public.ka_usage_events enable row level security;
alter table public.ka_admins enable row level security;

revoke all on public.ka_accounts,public.ka_memberships,public.ka_plans,public.ka_subscriptions,
 public.ka_documents,public.ka_document_chunks,public.ka_queries,public.ka_usage_events,public.ka_admins
 from public,anon,authenticated;
grant select on public.ka_accounts,public.ka_memberships,public.ka_plans,
 public.ka_subscriptions,public.ka_documents,public.ka_document_chunks,
 public.ka_queries,public.ka_usage_events to authenticated;

-- Keep privileged functions out of the API-exposed schema.
create schema if not exists ka_private;
revoke all on schema ka_private from public,anon,authenticated;
grant usage on schema ka_private to authenticated;
create or replace function ka_private.verified_user()
returns uuid language sql stable security definer
set search_path = ''
as $$
  select u.id from auth.users u
  where u.id=(select auth.uid()) and u.email_confirmed_at is not null
$$;
revoke all on function ka_private.verified_user() from public,anon,authenticated;
grant execute on function ka_private.verified_user() to authenticated;

-- Identity-based membership function avoids recursive membership policies.
create or replace function ka_private.can_read_account(target_account uuid)
returns boolean language sql stable security definer
set search_path = ''
as $$
  select exists (
    select 1 from public.ka_memberships m
    join public.ka_accounts a on a.id=m.account_id
    where m.account_id=target_account and m.user_id=(select ka_private.verified_user())
      and a.status='approved'
      and exists (
        select 1 from public.ka_subscriptions s
        join public.ka_plans p on p.code=s.plan_code and p.active
        where s.account_id=a.id and (
          (s.status='trialing' and s.trial_ends_at > now())
          or (s.status='active' and s.current_period_start <= now() and s.current_period_end > now())
        )
      )
  )
$$;
revoke all on function ka_private.can_read_account(uuid) from public,anon,authenticated;
grant execute on function ka_private.can_read_account(uuid) to authenticated;

create policy ka_plans_read on public.ka_plans for select to authenticated using (active=true);
create policy ka_account_read on public.ka_accounts for select to authenticated
  using (ka_private.can_read_account(id));
create policy ka_membership_read on public.ka_memberships for select to authenticated
  using (ka_private.can_read_account(account_id));
create policy ka_subscription_read on public.ka_subscriptions for select to authenticated
  using (ka_private.can_read_account(account_id));
create policy ka_document_read on public.ka_documents for select to authenticated
  using (ka_private.can_read_account(account_id) and status <> 'deleted');
create policy ka_chunks_read on public.ka_document_chunks for select to authenticated
  using (ka_private.can_read_account(account_id) and exists (
    select 1 from public.ka_documents d
    where d.id=document_id and d.account_id=ka_document_chunks.account_id and d.status='ready'
  ));
create policy ka_query_read on public.ka_queries for select to authenticated
  using (ka_private.can_read_account(account_id) and user_id=(select auth.uid()));
create policy ka_usage_read on public.ka_usage_events for select to authenticated
  using (ka_private.can_read_account(account_id) and user_id=(select auth.uid()));

-- Private bucket: intentionally no client Storage policies.
-- Backend service credentials must never reach the browser or a repository.
insert into storage.buckets(id,name,public,file_size_limit)
values ('ka-private','ka-private',false,25000000)
on conflict (id) do update set public=false, file_size_limit=25000000;
commit;

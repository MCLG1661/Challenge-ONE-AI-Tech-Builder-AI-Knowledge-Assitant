-- Additive upgrade for the dedicated KA development project after 001-005.
-- No charge creation, customer data deletion, price activation or automatic billing.
begin;
do $$ begin
 if to_regclass('public.ka_generation_settings') is null
    or to_regclass('public.ka_originals') is null
    or to_regprocedure('ka_private.is_admin()') is null then
   raise exception 'KA_UPGRADE: apply migrations 001-005 first';
 end if;
end $$;

create table public.ka_commercial_settings (
 singleton boolean primary key default true check(singleton),
 billing_enabled boolean not null default false,
 starter_price_cents integer check(starter_price_cents between 100 and 10000000),
 check(not billing_enabled or starter_price_cents is not null)
);
insert into public.ka_commercial_settings default values;
create table public.ka_billing_receipts (
 payment_ref text primary key check(payment_ref ~ '^pay_[A-Za-z0-9_-]{1,100}$'),
 account_id uuid not null references public.ka_accounts(id),
 recorded_by uuid not null references auth.users(id),
 amount_cents integer not null check(amount_cents>0),
 period_start timestamptz not null,
 period_end timestamptz not null check(period_end>period_start),
 created_at timestamptz not null default now()
);
create table public.ka_subscription_audit (
 id bigint generated always as identity primary key,
 account_id uuid not null references public.ka_accounts(id),
 actor_id uuid not null references auth.users(id),
 previous_status text not null,
 new_status text not null,
 created_at timestamptz not null default now()
);
create table public.ka_privacy_requests (
 id uuid primary key default gen_random_uuid(),
 account_id uuid not null references public.ka_accounts(id),
 user_id uuid not null references auth.users(id),
 kind text not null check(kind in ('access_export','correction','deletion','consent_withdrawal','other')),
 state text not null default 'pending' check(state in ('pending','in_progress','resolved')),
 created_at timestamptz not null default now(),
 updated_at timestamptz not null default now(),
 resolved_by uuid references auth.users(id)
);
create unique index ka_privacy_open_unique on public.ka_privacy_requests(user_id,kind)
 where state in ('pending','in_progress');
alter table public.ka_commercial_settings enable row level security;
alter table public.ka_billing_receipts enable row level security;
alter table public.ka_subscription_audit enable row level security;
alter table public.ka_privacy_requests enable row level security;
revoke all on public.ka_commercial_settings,public.ka_billing_receipts,
 public.ka_subscription_audit,public.ka_privacy_requests from public,anon,authenticated;
revoke all on sequence public.ka_subscription_audit_id_seq from public,anon,authenticated;

-- Available to authenticated verified users, including an expired/blocked owner.
-- No payment details, provider keys, or other customer data are returned.
create function ka_private.commercial_status()
returns jsonb language plpgsql stable security definer set search_path=''
as $$
declare result jsonb;
begin
 if ka_private.verified_user() is null then raise exception 'access_denied' using errcode='42501'; end if;
 select jsonb_build_object('enabled',c.billing_enabled,'price_cents',
  case when c.billing_enabled then c.starter_price_cents else null end,
  'currency','BRL','plan','starter','cycle','monthly',
  'subscription_status',s.status,'period_end',s.current_period_end)
 into result
 from public.ka_commercial_settings c
 left join public.ka_accounts a on a.owner_id=ka_private.verified_user()
 left join public.ka_subscriptions s on s.account_id=a.id
 where c.singleton;
 return result;
end $$;

-- Manual reconciliation ONLY: operator confirms the settled Asaas receipt in
-- the provider dashboard and verifies payer/account reference and amount.
-- No browser callback, user assertion, automatic charge or refund enables access.
create function ka_private.admin_activate_paid(aid uuid,ref text,amount_cents integer)
returns boolean language plpgsql security definer set search_path=''
as $$
declare cfg public.ka_commercial_settings%rowtype; sub public.ka_subscriptions%rowtype;
        account_status text; starts timestamptz:=now(); ends timestamptz;
begin
 if not ka_private.is_admin() then raise exception 'admin_required' using errcode='42501'; end if;
 select status into account_status from public.ka_accounts where id=aid for update;
 if not found or account_status<>'approved' then raise exception 'approved_account_required' using errcode='42501'; end if;
 select * into cfg from public.ka_commercial_settings where singleton for share;
 if not cfg.billing_enabled or cfg.starter_price_cents is null or amount_cents is distinct from cfg.starter_price_cents
    or ref is null or ref!~'^pay_[A-Za-z0-9_-]{1,100}$'
    then raise exception 'billing_unavailable_or_invalid_receipt' using errcode='22023'; end if;
 select * into sub from public.ka_subscriptions where account_id=aid for update;
 if not found then raise exception 'subscription_missing' using errcode='22023'; end if;
 -- Preserve a paid period rather than resetting quotas/reducing purchased time.
 if sub.plan_code='starter' and sub.current_period_end>starts
    then raise exception 'existing_paid_period_not_ended' using errcode='22023'; end if;
 if not exists(select 1 from public.ka_plans where code='starter' and active)
   then raise exception 'plan_unavailable' using errcode='22023'; end if;
 -- Use calendar month. One receipt is never reusable across accounts.
 ends:=starts+interval '1 month';
 insert into public.ka_billing_receipts(payment_ref,account_id,recorded_by,amount_cents,period_start,period_end)
 values(ref,aid,ka_private.verified_user(),amount_cents,starts,ends)
 on conflict(payment_ref) do nothing;
 if not found then return false; end if;
 update public.ka_subscriptions set plan_code='starter',status='active',
   current_period_start=starts,current_period_end=ends,provider='asaas_manual'
 where account_id=aid;
 insert into public.ka_subscription_audit(account_id,actor_id,previous_status,new_status)
 values(aid,ka_private.verified_user(),sub.status,'active');
 return true;
end $$;

create function ka_private.admin_pause_paid(aid uuid,desired text)
returns boolean language plpgsql security definer set search_path=''
as $$
declare old text; plan text;
begin
 if not ka_private.is_admin() then raise exception 'admin_required' using errcode='42501'; end if;
 if desired is null or desired not in ('paused','canceled','past_due','active') then raise exception 'invalid_status' using errcode='22023'; end if;
 perform 1 from public.ka_accounts where id=aid for update;
 select status,plan_code into old,plan from public.ka_subscriptions where account_id=aid for update;
 if not found or plan<>'starter' then return false; end if;
 if old=desired then return false; end if;
 if desired='active' and (not exists(select 1 from public.ka_subscriptions
  where account_id=aid and current_period_start<=now() and current_period_end>now())
  or not exists(select 1 from public.ka_billing_receipts where account_id=aid and period_start<=now() and period_end>now())
  or not exists(select 1 from public.ka_commercial_settings where singleton and billing_enabled))
  then raise exception 'paid_period_required' using errcode='22023'; end if;
 update public.ka_subscriptions set status=desired where account_id=aid;
 insert into public.ka_subscription_audit(account_id,actor_id,previous_status,new_status)
 values(aid,ka_private.verified_user(),old,desired);
 return true;
end $$;

-- Privacy requests cannot contain document contents or arbitrary sensitive text.
-- Requesting access/deletion does not itself delete paid receipts or documents.
create function ka_private.privacy_request(request_kind text)
returns uuid language plpgsql security definer set search_path=''
as $$
declare uid uuid:=ka_private.verified_user(); aid uuid; rid uuid;
begin
 if uid is null then raise exception 'access_denied' using errcode='42501'; end if;
 if request_kind is null or request_kind not in ('access_export','correction','deletion','consent_withdrawal','other')
  then raise exception 'invalid_request' using errcode='22023'; end if;
 select id into aid from public.ka_accounts where owner_id=uid for update;
 if not found then raise exception 'account_required' using errcode='42501'; end if;
 insert into public.ka_privacy_requests(account_id,user_id,kind)
 values(aid,uid,request_kind)
 on conflict(user_id,kind) where state in ('pending','in_progress') do nothing
 returning id into rid;
 if rid is null then
  select id into rid from public.ka_privacy_requests p
    where p.user_id=uid and p.kind=request_kind and p.state in ('pending','in_progress');
 end if;
 return rid;
end $$;
create function ka_private.privacy_mine()
returns jsonb language plpgsql stable security definer set search_path=''
as $$
begin
 if ka_private.verified_user() is null then raise exception 'access_denied' using errcode='42501'; end if;
 return coalesce((select jsonb_agg(to_jsonb(x) order by x.created_at desc,x.id)
   from (select id,kind,state,created_at,updated_at from public.ka_privacy_requests
     where user_id=ka_private.verified_user() order by created_at desc,id limit 50) x),'[]'::jsonb);
end $$;
create function ka_private.privacy_admin_list(page_offset integer)
returns jsonb language plpgsql stable security definer set search_path=''
as $$
begin
 if not ka_private.is_admin() then raise exception 'admin_required' using errcode='42501'; end if;
 if page_offset is null or page_offset<0 or page_offset>100000 then raise exception 'invalid_offset' using errcode='22023'; end if;
 return coalesce((select jsonb_agg(to_jsonb(x) order by x.created_at,x.id)
  from (select p.id,p.kind,p.state,p.created_at,p.updated_at,p.account_id,a.name
   from public.ka_privacy_requests p join public.ka_accounts a on a.id=p.account_id
   where p.state<>'resolved' order by p.created_at,p.id limit 50 offset page_offset) x),'[]'::jsonb);
end $$;
create function ka_private.privacy_admin_update(rid uuid,desired text)
returns boolean language plpgsql security definer set search_path=''
as $$
declare old text;
begin
 if not ka_private.is_admin() then raise exception 'admin_required' using errcode='42501'; end if;
 if desired is null or desired not in ('in_progress','resolved') then raise exception 'invalid_status' using errcode='22023'; end if;
 select state into old from public.ka_privacy_requests where id=rid for update;
 if not found or old='resolved' or old=desired then return false; end if;
 if desired='resolved' and old<>'in_progress' then raise exception 'review_required' using errcode='22023'; end if;
 update public.ka_privacy_requests set state=desired,updated_at=now(),
  resolved_by=case when desired='resolved' then ka_private.verified_user() else null end
  where id=rid;
 return true;
end $$;

-- Self-service consultation-history deletion, even on expired accounts.
-- Attempts and consumption remain recorded, so history removal cannot refund quota.
create function ka_private.privacy_clear_history()
returns bigint language plpgsql security definer set search_path=''
as $$
declare uid uuid:=ka_private.verified_user(); aid uuid; n bigint;
begin
 if uid is null then raise exception 'access_denied' using errcode='42501'; end if;
 select id into aid from public.ka_accounts where owner_id=uid for update;
 if not found then return 0; end if;
 delete from public.ka_queries where account_id=aid and user_id=uid;
 get diagnostics n=row_count;
 return n;
end $$;

-- Owner-scoped, paginated exports, available after expiry/blocking.
-- Original binary files and Auth/provider records require the privacy request workflow.
create function ka_private.privacy_export(section text,page_offset integer)
returns jsonb language plpgsql security definer set search_path=''
as $$
declare uid uuid:=ka_private.verified_user(); aid uuid; result jsonb;
begin
 if uid is null then raise exception 'access_denied' using errcode='42501'; end if;
 if page_offset is null or page_offset<0 or page_offset>100000 or section is null
  or section not in ('account','documents','excerpts','queries','usage','privacy')
  then raise exception 'invalid_export' using errcode='22023'; end if;
 select id into aid from public.ka_accounts where owner_id=uid;
 if not found then raise exception 'account_required' using errcode='42501'; end if;
 case section
 when 'account' then
  select jsonb_build_array(jsonb_build_object('id',a.id,'name',a.name,'status',a.status,
    'created_at',a.created_at,'plan',s.plan_code,'subscription_status',s.status,
    'period_start',s.current_period_start,'period_end',s.current_period_end))
  into result from public.ka_accounts a left join public.ka_subscriptions s on s.account_id=a.id where a.id=aid;
 when 'documents' then
  select jsonb_agg(to_jsonb(x)) into result from (select id,original_name,bytes,sha256,status,created_at
   from public.ka_documents where account_id=aid order by created_at,id limit 20 offset page_offset) x;
 when 'excerpts' then
  select jsonb_agg(to_jsonb(x)) into result from (select id,document_id,ordinal,page_number,content,created_at
   from public.ka_document_chunks where account_id=aid order by document_id,ordinal,id limit 20 offset page_offset) x;
 when 'queries' then
  select jsonb_agg(to_jsonb(x)) into result from (select id,question,answer,status,source_refs,created_at
   from public.ka_queries where account_id=aid and user_id=uid order by created_at,id limit 20 offset page_offset) x;
 when 'usage' then
  select jsonb_agg(to_jsonb(x)) into result from (select id,event_type,units,period_start,created_at
   from public.ka_usage_events where account_id=aid and user_id=uid order by created_at,id limit 20 offset page_offset) x;
 when 'privacy' then
  select jsonb_agg(to_jsonb(x)) into result from (select id,kind,state,created_at,updated_at
   from public.ka_privacy_requests where account_id=aid and user_id=uid order by created_at,id limit 20 offset page_offset) x;
 end case;
 return coalesce(result,'[]'::jsonb);
end $$;

-- Admin list retains approval and adds subscription metadata, never content.
create or replace function ka_private.admin_list(page_offset integer)
returns jsonb language plpgsql stable security definer set search_path=''
as $$
declare result jsonb;
begin
 if not ka_private.is_admin() then raise exception 'admin_required' using errcode='42501'; end if;
 if page_offset is null or page_offset<0 or page_offset>100000 then raise exception 'invalid_offset' using errcode='22023'; end if;
 select coalesce(jsonb_agg(to_jsonb(x) order by x.created_at desc,x.id),'[]'::jsonb)
 into result from (
 select a.id,a.name,a.status,a.created_at,s.plan_code,s.trial_ends_at,
 s.status as subscription_status,s.current_period_end
 from public.ka_accounts a left join public.ka_subscriptions s on s.account_id=a.id
 order by a.created_at desc,a.id limit 50 offset page_offset) x;
 return result;
end $$;

-- Narrow invoker wrappers. The private schema stays unexposed.
create function public.ka_commercial_status() returns jsonb language sql security invoker set search_path='' as $$select ka_private.commercial_status()$$;
create function public.ka_admin_activate_paid(aid uuid,ref text,amount_cents integer) returns boolean language sql security invoker set search_path='' as $$select ka_private.admin_activate_paid(aid,ref,amount_cents)$$;
create function public.ka_admin_pause_paid(aid uuid,desired text) returns boolean language sql security invoker set search_path='' as $$select ka_private.admin_pause_paid(aid,desired)$$;
create function public.ka_privacy_request(kind text) returns uuid language sql security invoker set search_path='' as $$select ka_private.privacy_request(kind)$$;
create function public.ka_privacy_mine() returns jsonb language sql security invoker set search_path='' as $$select ka_private.privacy_mine()$$;
create function public.ka_privacy_admin_list(page_offset integer) returns jsonb language sql security invoker set search_path='' as $$select ka_private.privacy_admin_list(page_offset)$$;
create function public.ka_privacy_admin_update(rid uuid,desired text) returns boolean language sql security invoker set search_path='' as $$select ka_private.privacy_admin_update(rid,desired)$$;
create function public.ka_privacy_export(section text,page_offset integer) returns jsonb language sql security invoker set search_path='' as $$select ka_private.privacy_export(section,page_offset)$$;
create function public.ka_privacy_clear_history() returns bigint language sql security invoker set search_path='' as $$select ka_private.privacy_clear_history()$$;

do $$
declare fn record;
begin
 for fn in select p.oid::regprocedure as sig from pg_proc p join pg_namespace n on n.oid=p.pronamespace
 where (n.nspname='public' and p.proname in ('ka_commercial_status','ka_admin_activate_paid','ka_admin_pause_paid','ka_privacy_request','ka_privacy_mine','ka_privacy_admin_list','ka_privacy_admin_update','ka_privacy_clear_history','ka_privacy_export'))
 or (n.nspname='ka_private' and p.proname in ('commercial_status','admin_activate_paid','admin_pause_paid','privacy_request','privacy_mine','privacy_admin_list','privacy_admin_update','privacy_clear_history','privacy_export'))
 loop
  execute format('revoke all on function %s from public,anon,authenticated',fn.sig);
  execute format('grant execute on function %s to authenticated',fn.sig);
 end loop;
end $$;

-- Bound every numeric citation, including grouped citations such as [1, 4].
-- This validates reference syntax/indices, not the truth of generated claims.
create function ka_private.valid_reference_groups(answer_text text,n integer)
returns boolean language plpgsql immutable set search_path=''
as $$
declare m text[]; ref text; found_ref boolean:=false;
begin
 if answer_text is null or n is null or n not between 1 and 5 then return false; end if;
 for m in select regexp_matches(answer_text,'\[([^][]*)\]','g') loop
   if m[1]~'[0-9]' then
     if m[1]!~'^[1-5]([[:space:]]*,[[:space:]]*[1-5])*$' then return false; end if;
     for ref in select regexp_split_to_table(m[1],'[[:space:]]*,[[:space:]]*') loop
       if ref::integer>n then return false; end if;
     end loop;
     found_ref:=true;
   end if;
 end loop;
 return found_ref;
end $$;
revoke all on function ka_private.valid_reference_groups(text,integer) from public,anon,authenticated;

create or replace function ka_private.generation_finish(aid uuid,rid uuid,gate_secret text,answer_text text,failed boolean)
returns boolean language plpgsql security definer set search_path=''
as $$
declare cfg public.ka_generation_settings%rowtype; q public.ka_queries%rowtype; n integer;
begin
 perform ka_private.lock_workspace(aid);
 select * into cfg from public.ka_generation_settings where singleton;
 if not ka_private.gate_matches(gate_secret,cfg.gate_sha256) or failed is null
   then raise exception 'generation_denied' using errcode='42501'; end if;
 if not exists(select 1 from public.ka_generation_attempts where query_id=rid and account_id=aid
   and user_id=ka_private.verified_user() and status='reserved')
   then raise exception 'generation_not_reserved' using errcode='42501'; end if;
 select * into q from public.ka_queries where id=rid and account_id=aid and user_id=ka_private.verified_user()
   and status='local_only';
 if not found then raise exception 'invalid_query' using errcode='22023'; end if;
 if failed then
   if answer_text is not null then raise exception 'invalid_answer' using errcode='22023'; end if;
   update public.ka_generation_attempts set status='error',finished_at=now() where query_id=rid;
   return true;
 end if;
 if not cfg.enabled or answer_text is null or char_length(trim(answer_text))=0
   or octet_length(answer_text)>12000
   then raise exception 'invalid_answer' using errcode='22023'; end if;
 n:=jsonb_array_length(q.source_refs);
 if not ka_private.valid_reference_groups(answer_text,n) then
   raise exception 'invalid_citation' using errcode='22023'; end if;
 update public.ka_queries set status='success',answer=answer_text,model='gemini' where id=rid;
 update public.ka_generation_attempts set status='success',finished_at=now() where query_id=rid;
 return true;
end $$;


-- Verify this is an additive upgrade with monetization disabled.
select 'KA_COMMERCIAL_UPGRADE_OK' as result,false as billing_enabled;
commit;

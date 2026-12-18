-- Prime Knowledge Assistant only: scoped hosted Asaas checkout. No payments created.
begin;
create table ka_private.checkout_config (
 singleton boolean primary key default true check(singleton),
 proof_hash text not null check(proof_hash ~ '^[a-f0-9]{64}$'),
 webhook_id text not null check(length(webhook_id) between 1 and 128)
);
alter table ka_private.checkout_config enable row level security;
revoke all on ka_private.checkout_config from public,anon,authenticated;
create table ka_private.checkout_orders (
 id uuid primary key default gen_random_uuid(),
 account_id uuid not null references public.ka_accounts(id),
 cents integer not null check(cents>0),
 state text not null default 'reserved' check(state in ('reserved','open','active','closed')),
 checkout_id text unique,
 subscription_id text unique,
 created_at timestamptz not null default now()
);
create unique index checkout_live_account on ka_private.checkout_orders(account_id) where state in ('reserved','open','active');
alter table ka_private.checkout_orders enable row level security;
revoke all on ka_private.checkout_orders from public,anon,authenticated;
alter table public.ka_billing_receipts alter column recorded_by drop not null;
alter table public.ka_billing_receipts add column source text not null default 'manual' check(source in ('manual','asaas_checkout'));
alter table public.ka_billing_receipts add column revoked_at timestamptz;
alter table public.ka_billing_receipts add constraint ka_receipt_actor check((source='manual' and recorded_by is not null) or (source='asaas_checkout' and recorded_by is null));
create function ka_private.checkout_configure(digest_hex text,hook text) returns boolean
language plpgsql security definer set search_path='' as $$
begin
 if not ka_private.is_admin() or ka_private.release_state()<>'production' then raise exception 'denied' using errcode='42501'; end if;
 if digest_hex !~ '^[a-f0-9]{64}$' or hook is null or length(hook)>128 then raise exception 'invalid'; end if;
 insert into ka_private.checkout_config(singleton,proof_hash,webhook_id) values(true,digest_hex,hook)
 on conflict(singleton) do update set proof_hash=excluded.proof_hash,webhook_id=excluded.webhook_id;
 return true;
end $$;
create function public.ka_checkout_configure(digest_hex text,hook text) returns boolean
 language sql security invoker set search_path='' as $$select ka_private.checkout_configure(digest_hex,hook)$$;
revoke all on function ka_private.checkout_configure(text,text),public.ka_checkout_configure(text,text) from public,anon,authenticated;
grant execute on function ka_private.checkout_configure(text,text),public.ka_checkout_configure(text,text) to authenticated;
create function ka_private.checkout_status() returns jsonb language plpgsql stable security definer set search_path='' as $$
declare a uuid; o ka_private.checkout_orders%rowtype; ready bool;
begin
 if ka_private.verified_user() is null then raise exception 'denied' using errcode='42501'; end if;
 select exists(select 1 from ka_private.checkout_config where singleton) and exists(select 1 from public.ka_commercial_settings where singleton and release_mode='production' and billing_enabled) into ready;
 select id into a from public.ka_accounts where owner_id=ka_private.verified_user() and status='approved';
 select * into o from ka_private.checkout_orders where account_id=a and state in ('reserved','open','active');
 return jsonb_build_object('ready',ready,'eligible',a is not null,'state',o.state,'checkout_id',o.checkout_id,'has_subscription',o.subscription_id is not null,'subscription_id',o.subscription_id);
end $$;
create function public.ka_checkout_status() returns jsonb language sql security invoker set search_path='' as $$select ka_private.checkout_status()$$;
revoke all on function ka_private.checkout_status(),public.ka_checkout_status() from public,anon,authenticated;
grant execute on function ka_private.checkout_status(),public.ka_checkout_status() to authenticated;
-- Scoped server capability, derived separately from the existing provider credential.
-- The database stores only a SHA-256 digest, never the Asaas key or the capability itself.
create function ka_private.checkout_operation(proof text,op text,d jsonb) returns jsonb
language plpgsql security definer set search_path='' as $$
declare a public.ka_accounts%rowtype; cfg public.ka_commercial_settings%rowtype;
 o ka_private.checkout_orders%rowtype; sub public.ka_subscriptions%rowtype;
 oid uuid; requested_oid uuid; aid uuid; cid text; sid text; pid text; cents int; starts timestamptz; ends timestamptz;
begin
 if proof is null or proof !~ '^[a-f0-9]{64}$' or not exists(
  select 1 from ka_private.checkout_config where singleton and proof_hash=encode(extensions.digest(proof,'sha256'),'hex')
 ) then raise exception 'denied' using errcode='42501'; end if;
 select * into cfg from public.ka_commercial_settings where singleton for share;
 if cfg.release_mode<>'production' then raise exception 'denied' using errcode='42501'; end if;
 if op='reserve' then
  if not cfg.billing_enabled or not exists(select 1 from public.ka_plans where code='starter' and active) then raise exception 'unavailable'; end if;
  select * into a from public.ka_accounts where owner_id=ka_private.verified_user() and status='approved' for update;
  if not found then raise exception 'denied' using errcode='42501'; end if;
  select * into sub from public.ka_subscriptions where account_id=a.id for update;
  if not found then raise exception 'subscription_required'; end if;
  select * into o from ka_private.checkout_orders where account_id=a.id and state in ('reserved','open','active') for update;
  if found then return jsonb_build_object('id',o.id,'state',o.state,'checkout_id',o.checkout_id,'cents',o.cents); end if;
  if sub.plan_code='starter' and sub.current_period_end>now() then raise exception 'paid_period_active'; end if;
  insert into ka_private.checkout_orders(account_id,cents) values(a.id,cfg.starter_price_cents) returning * into o;
  return jsonb_build_object('id',o.id,'state','new','cents',o.cents);
 end if;
 -- Every callback is associated with a reserved Knowledge order or a known provider identifier.
 cid:=nullif(d->>'checkout_id',''); sid:=nullif(d->>'subscription_id',''); pid:=nullif(d->>'payment_id','');
 if nullif(d->>'order_id','') is not null then oid:=(d->>'order_id')::uuid; requested_oid:=oid; end if;
 if cid is not null and (length(cid)>128 or cid !~ '^[A-Za-z0-9_-]+$') then raise exception 'invalid_checkout'; end if;
 if sid is not null and sid !~ '^sub_[A-Za-z0-9_-]{1,100}$' then raise exception 'invalid_subscription'; end if;
 select id,account_id into oid,aid from ka_private.checkout_orders
 where (oid is not null and id=oid) or (cid is not null and checkout_id=cid) or (sid is not null and subscription_id=sid)
 order by created_at desc limit 1;
 if not found then return jsonb_build_object('matched',false); end if;
 select * into a from public.ka_accounts where id=aid for update;
 select * into o from ka_private.checkout_orders where id=oid for update;
 if (requested_oid is not null and o.id<>requested_oid) or (cid is not null and o.checkout_id is not null and o.checkout_id<>cid) or (sid is not null and o.subscription_id is not null and o.subscription_id<>sid) then raise exception 'provider_conflict'; end if;
 if op='match' then return jsonb_build_object('matched',true,'id',o.id,'checkout_id',o.checkout_id,'subscription_id',o.subscription_id,'cents',o.cents,'state',o.state); end if;
 if op='attach' then
  if cid is null or o.state='closed' then raise exception 'invalid_checkout'; end if;
  update ka_private.checkout_orders set checkout_id=coalesce(checkout_id,cid),state=case when state='reserved' then 'open' else state end where id=o.id;
 elsif op='expire' then
  if o.subscription_id is null and o.state in ('reserved','open') then update ka_private.checkout_orders set state='closed' where id=o.id; end if;
 elsif op='bind' then
  if sid is null then raise exception 'invalid_subscription'; end if;
  if o.state='closed' and o.subscription_id is null then raise exception 'closed_order'; end if;
  update ka_private.checkout_orders set subscription_id=coalesce(subscription_id,sid),state=case when state='closed' then 'closed' else 'active' end where id=o.id;
 elsif op='close' then
  if sid is null or o.subscription_id is distinct from sid then raise exception 'invalid_subscription'; end if;
  update ka_private.checkout_orders set state='closed' where id=o.id;
 elsif op='paid' then
  cents:=(d->>'cents')::int;
  if sid is null or pid is null or pid !~ '^pay_[A-Za-z0-9_-]{1,100}$' or cents is distinct from o.cents then raise exception 'invalid_receipt'; end if;
  if o.state='closed' and o.subscription_id is null then raise exception 'closed_order'; end if;
  if exists(select 1 from public.ka_billing_receipts where payment_ref=pid and account_id=a.id and source='asaas_checkout') then return jsonb_build_object('matched',true,'duplicate',true); end if;
  select * into sub from public.ka_subscriptions where account_id=a.id for update;
  if not found then raise exception 'subscription_required'; end if;
  if sub.provider_subscription_id is not null and sub.provider_subscription_id<>sid and sub.current_period_end>now() then raise exception 'other_paid_period'; end if;
  if sub.provider='asaas_manual' and sub.current_period_end>now() then raise exception 'manual_paid_period'; end if;
  starts:=now(); ends:=case when sub.provider='asaas_checkout' and sub.provider_subscription_id=sid then greatest(starts,coalesce(sub.current_period_end,starts)) else starts end+interval '1 month';
  insert into public.ka_billing_receipts(payment_ref,account_id,recorded_by,amount_cents,period_start,period_end,source)
  values(pid,a.id,null,cents,starts,ends,'asaas_checkout');
  update ka_private.checkout_orders set subscription_id=coalesce(subscription_id,sid),state=case when state='closed' then 'closed' else 'active' end where id=o.id;
  update public.ka_subscriptions set plan_code='starter',status=case when a.status='approved' and sub.status<>'paused' then 'active' else 'paused' end,
  current_period_start=starts,current_period_end=ends,provider='asaas_checkout',provider_subscription_id=sid where account_id=a.id;
 elsif op='revoke' then
  if pid is null or sid is null or o.subscription_id is distinct from sid then raise exception 'invalid_receipt'; end if;
  update public.ka_billing_receipts set revoked_at=now() where payment_ref=pid and account_id=a.id and source='asaas_checkout' and revoked_at is null;
  if found then update public.ka_subscriptions set status='paused' where account_id=a.id and provider_subscription_id=sid; end if;
 else raise exception 'unknown_operation';
 end if;
 return jsonb_build_object('matched',true);
end $$;
create function public.ka_checkout_operation(proof text,op text,d jsonb) returns jsonb
 language sql security invoker set search_path='' as $$select ka_private.checkout_operation(proof,op,d)$$;
-- No pre-existing private routines are executable by anon. Only this scoped entry point is granted.
grant usage on schema ka_private to anon;
alter default privileges in schema ka_private revoke execute on functions from public;
revoke all on function ka_private.checkout_operation(text,text,jsonb),public.ka_checkout_operation(text,text,jsonb) from public,anon,authenticated;
grant execute on function ka_private.checkout_operation(text,text,jsonb),public.ka_checkout_operation(text,text,jsonb) to anon,authenticated;
create or replace function ka_private.admin_pause_paid(aid uuid,desired text)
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
  or not exists(select 1 from public.ka_billing_receipts where account_id=aid and period_start<=now() and period_end>now() and revoked_at is null)
  or not exists(select 1 from public.ka_commercial_settings where singleton and billing_enabled))
  then raise exception 'paid_period_required' using errcode='22023'; end if;
 update public.ka_subscriptions set status=desired where account_id=aid;
 insert into public.ka_subscription_audit(account_id,actor_id,previous_status,new_status)
 values(aid,ka_private.verified_user(),old,desired);
 return true;
end $$;
commit;
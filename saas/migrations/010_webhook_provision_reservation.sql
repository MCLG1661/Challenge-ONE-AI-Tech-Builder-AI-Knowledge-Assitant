-- Knowledge only: prevent duplicate webhook provisioning across concurrent sessions.
begin;
create table ka_private.webhook_provision_attempt (
 singleton boolean primary key default true check(singleton),
 claim_id uuid not null default gen_random_uuid(),
 claimed_at timestamptz not null default now()
);
alter table ka_private.webhook_provision_attempt enable row level security;
revoke all on ka_private.webhook_provision_attempt from public,anon,authenticated;
create function ka_private.webhook_provision_reservation(action text,claim uuid default null) returns jsonb
language plpgsql security definer set search_path='' as $$
declare held uuid; notification_email text;
begin
 if not coalesce(ka_private.is_admin(),false) or ka_private.release_state() is distinct from 'production' then
  raise exception 'denied' using errcode='42501';
 end if;
 if action='release' then
  delete from ka_private.webhook_provision_attempt where claim_id=claim;
  return jsonb_build_object('released',found);
 elsif action='claim' then
  if exists(select 1 from ka_private.checkout_config where singleton) then return jsonb_build_object('claimed',false); end if;
  select u.email into notification_email from auth.users u where u.id=ka_private.verified_user() and u.email_confirmed_at is not null;
  if notification_email is null or length(notification_email)>254 or notification_email !~ '^[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+$' then raise exception 'verified_email_required'; end if;
  insert into ka_private.webhook_provision_attempt(singleton) values(true) on conflict(singleton) do nothing returning claim_id into held;
  if not found then return jsonb_build_object('claimed',false); end if;
  return jsonb_build_object('claimed',true,'id',held,'email',notification_email);
 end if;
 raise exception 'invalid_action' using errcode='22023';
end $$;
create function public.ka_webhook_provision_reservation(action text,claim uuid default null) returns jsonb
language sql security invoker set search_path='' as $$select ka_private.webhook_provision_reservation(action,claim)$$;
revoke all on function ka_private.webhook_provision_reservation(text,uuid),public.ka_webhook_provision_reservation(text,uuid) from public,anon,authenticated;
grant execute on function ka_private.webhook_provision_reservation(text,uuid),public.ka_webhook_provision_reservation(text,uuid) to authenticated;
commit;

-- Enrollment and admin operations. Dedicated, non-production Supabase project.
-- Only public wrappers are exposed. Never expose ka_private in Data API settings.
begin;

create table public.ka_admin_audit (
  id bigint generated always as identity primary key,
  actor_id uuid not null references auth.users(id),
  account_id uuid not null references public.ka_accounts(id),
  previous_status text not null check (previous_status in ('pending','approved','blocked')),
  new_status text not null check (new_status in ('pending','approved','blocked')),
  created_at timestamptz not null default now()
);
alter table public.ka_admin_audit enable row level security;
revoke all on public.ka_admin_audit from public,anon,authenticated;
revoke all on sequence public.ka_admin_audit_id_seq from public,anon,authenticated;

-- Enrollment is idempotent and uses verified auth identity, never a supplied user ID.
create function ka_private.enroll(account_name text)
returns uuid language plpgsql security definer set search_path = ''
as $$
declare uid uuid := ka_private.verified_user();
        aid uuid;
begin
  if uid is null then raise exception 'verified_identity_required' using errcode='42501'; end if;
  if account_name is null or char_length(trim(account_name)) not between 2 and 120 then
    raise exception 'invalid_account_name' using errcode='22023';
  end if;
  insert into public.ka_accounts(owner_id,name)
  values(uid,trim(account_name)) on conflict(owner_id) do nothing;
  select id into strict aid from public.ka_accounts where owner_id=uid;
  insert into public.ka_memberships(account_id,user_id,role)
  values(aid,uid,'owner') on conflict(account_id,user_id) do nothing;
  return aid;
end;
$$;

-- Only the caller's own account metadata; available even when blocked/expired.
create function ka_private.my_account()
returns jsonb language sql stable security definer set search_path = ''
as $$
  select jsonb_build_object('id',a.id,'name',a.name,'status',a.status,
    'plan',s.plan_code,'subscription_status',s.status,'trial_ends_at',s.trial_ends_at,
    'access_granted',ka_private.can_read_account(a.id))
  from public.ka_accounts a
  left join public.ka_subscriptions s on s.account_id=a.id
  where a.owner_id=ka_private.verified_user()
$$;

create function ka_private.is_admin()
returns boolean language sql stable security definer set search_path = ''
as $$
  select exists(select 1 from public.ka_admins where user_id=ka_private.verified_user())
$$;

-- Admins see operational metadata only, never customer documents or questions.
create function ka_private.admin_list(page_offset integer)
returns jsonb language plpgsql stable security definer set search_path = ''
as $$
declare result jsonb;
begin
  if not ka_private.is_admin() then raise exception 'admin_required' using errcode='42501'; end if;
  if page_offset is null or page_offset<0 or page_offset>100000 then
    raise exception 'invalid_offset' using errcode='22023';
  end if;
  select coalesce(jsonb_agg(to_jsonb(x) order by x.created_at desc,x.id),'[]'::jsonb)
  into result from (
    select a.id,a.name,a.status,a.created_at,s.plan_code,s.trial_ends_at
    from public.ka_accounts a left join public.ka_subscriptions s on s.account_id=a.id
    order by a.created_at desc,a.id limit 50 offset page_offset
  ) x;
  return result;
end;
$$;

-- Lock before transition; blocking immediately removes RLS access.
-- The first approval begins a 7-day (168-hour) free trial. Reapproval never extends it.
create function ka_private.admin_set_status(target_account uuid, desired_status text)
returns boolean language plpgsql security definer set search_path = ''
as $$
declare old_status text;
        actor uuid := ka_private.verified_user();
begin
  if not ka_private.is_admin() then raise exception 'admin_required' using errcode='42501'; end if;
  if desired_status is null or desired_status not in ('approved','blocked') then
    raise exception 'invalid_status' using errcode='22023';
  end if;
  select status into old_status from public.ka_accounts where id=target_account for update;
  if not found then raise exception 'unknown_account' using errcode='22023'; end if;
  if old_status=desired_status then return false; end if;
  if desired_status='approved' then
    insert into public.ka_subscriptions(account_id,plan_code,status,trial_ends_at,
      current_period_start,current_period_end)
    values(target_account,'trial','trialing',now()+interval '168 hours',
           now(),now()+interval '168 hours')
    on conflict(account_id) do nothing;
  end if;
  update public.ka_accounts set status=desired_status where id=target_account;
  insert into public.ka_admin_audit(actor_id,account_id,previous_status,new_status)
  values(actor,target_account,old_status,desired_status);
  return true;
end;
$$;

revoke all on function ka_private.enroll(text),ka_private.my_account(),ka_private.is_admin(),
  ka_private.admin_list(integer),ka_private.admin_set_status(uuid,text)
  from public,anon,authenticated;
grant execute on function ka_private.enroll(text),ka_private.my_account(),ka_private.is_admin(),
  ka_private.admin_list(integer),ka_private.admin_set_status(uuid,text) to authenticated;

-- Invoker wrappers expose only these narrow RPCs to authenticated clients.
create function public.ka_enroll(account_name text) returns uuid
language sql security invoker set search_path='' as $$
  select ka_private.enroll(account_name)
$$;
create function public.ka_my_account() returns jsonb
language sql stable security invoker set search_path='' as $$
  select ka_private.my_account()
$$;
create function public.ka_is_admin() returns boolean
language sql stable security invoker set search_path='' as $$
  select ka_private.is_admin()
$$;
create function public.ka_admin_list(page_offset integer) returns jsonb
language sql stable security invoker set search_path='' as $$
  select ka_private.admin_list(page_offset)
$$;
create function public.ka_admin_set_status(target_account uuid,desired_status text) returns boolean
language sql security invoker set search_path='' as $$
  select ka_private.admin_set_status(target_account,desired_status)
$$;
revoke all on function public.ka_enroll(text),public.ka_my_account(),public.ka_is_admin(),
  public.ka_admin_list(integer),public.ka_admin_set_status(uuid,text)
  from public,anon,authenticated;
grant execute on function public.ka_enroll(text),public.ka_my_account(),public.ka_is_admin(),
  public.ka_admin_list(integer),public.ka_admin_set_status(uuid,text) to authenticated;
commit;

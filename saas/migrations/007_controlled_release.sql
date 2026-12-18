-- Additive release interlock. Default preserves development behavior.
-- No configuration activation, user changes, payments or external calls.
begin;
alter table public.ka_commercial_settings
 add column release_mode text not null default 'development'
 check (release_mode in ('development','production'));

-- Report only non-sensitive mode/readiness to authenticated users.
create function ka_private.release_state() returns text
language sql stable security definer set search_path='' as $$
 select case
  when c.release_mode='production' and
   (not exists(select 1 from public.ka_generation_settings where singleton and not enabled)
    or not exists(select 1 from public.ka_original_settings where singleton and not enabled))
  then 'blocked'
  else c.release_mode end
 from public.ka_commercial_settings c where c.singleton
$$;
create function public.ka_release_state() returns text
language sql stable security invoker set search_path='' as $$
 select ka_private.release_state()
$$;
revoke all on function ka_private.release_state(),public.ka_release_state() from public,anon,authenticated;
grant execute on function ka_private.release_state(),public.ka_release_state() to authenticated;

-- Only an already provisioned verified operator is eligible for MFA setup.
create function ka_private.operator_mfa_required() returns boolean
language sql stable security definer set search_path='' as $$
 select exists(select 1 from public.ka_commercial_settings where singleton and release_mode='production')
    and exists(select 1 from public.ka_admins where user_id=ka_private.verified_user())
    and coalesce(auth.jwt()->>'aal','aal1')<>'aal2'
$$;
create function public.ka_operator_mfa_required() returns boolean
language sql stable security invoker set search_path='' as $$
 select ka_private.operator_mfa_required()
$$;
revoke all on function ka_private.operator_mfa_required(),public.ka_operator_mfa_required()
 from public,anon,authenticated;
grant execute on function ka_private.operator_mfa_required(),public.ka_operator_mfa_required() to authenticated;

-- Existing administrator RPCs all call this exact guard. AAL2 from the
-- server-verified JWT is mandatory after production is authorized.
create or replace function ka_private.is_admin() returns boolean
language sql stable security definer set search_path='' as $$
 select exists(select 1 from public.ka_admins where user_id=ka_private.verified_user())
    and exists(select 1 from public.ka_commercial_settings where singleton and
        (release_mode='development' or
         (release_mode='production' and ka_private.release_state()='production'
          and coalesce(auth.jwt()->>'aal','aal1')='aal2')))
$$;
revoke all on function ka_private.is_admin() from public,anon,authenticated;
grant execute on function ka_private.is_admin() to authenticated;
commit;

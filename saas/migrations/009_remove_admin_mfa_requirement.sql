-- Marcus expressly authorized removal of the second factor from all PKA production administrative operations, including billing and customer changes.
-- Preserve verified-email authentication, the existing administrator allowlist, and release-state checks.
CREATE OR REPLACE FUNCTION ka_private.is_admin()
 RETURNS boolean
 LANGUAGE sql
 STABLE SECURITY DEFINER
 SET search_path TO ''
AS $function$
 select exists(select 1 from public.ka_admins where user_id=ka_private.verified_user())
    and exists(select 1 from public.ka_commercial_settings where singleton and
        (release_mode='development' or
         (release_mode='production' and ka_private.release_state()='production')))
$function$;

CREATE OR REPLACE FUNCTION ka_private.operator_mfa_required()
 RETURNS boolean
 LANGUAGE sql
 STABLE SECURITY DEFINER
 SET search_path TO ''
AS $function$
 select false
$function$;

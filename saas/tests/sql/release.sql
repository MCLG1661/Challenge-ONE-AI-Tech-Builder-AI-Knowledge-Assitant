\set ON_ERROR_STOP on
begin;
insert into auth.users values('00000000-0000-0000-0000-000000000071',now()),
 ('00000000-0000-0000-0000-000000000072',now());
insert into public.ka_admins(user_id) values('00000000-0000-0000-0000-000000000071');
create schema test;
create function test.ok(value boolean,label text) returns void language plpgsql as $$
begin if value is distinct from true then raise exception 'FAIL: %',label; end if;
raise notice 'PASS: %',label; end $$;
grant usage on schema test to anon,authenticated;
grant execute on function test.ok(boolean,text) to anon,authenticated;
set local role anon;
select test.ok(not has_function_privilege(current_user,'public.ka_release_state()','EXECUTE'),'anon release state denied');
reset role;
set local role authenticated;
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000071',true);
select set_config('request.jwt.claims','{"aal":"aal1"}',true);
select test.ok(public.ka_is_admin(),'DEV operator unaffected');
select test.ok(public.ka_release_state()='development','DEV remains default');
reset role;
update public.ka_commercial_settings set release_mode='production';
set local role authenticated;
select test.ok(public.ka_release_state()='production','production readiness only with both features off');
select test.ok(public.ka_operator_mfa_required(),'production operator MFA required');
select test.ok(not public.ka_is_admin(),'AAL1 operator denied');
do $$ begin
 perform public.ka_admin_list(0);
 raise exception 'FAIL: AAL1 admin list accepted';
exception when insufficient_privilege then null; end $$;
select set_config('request.jwt.claims','{"aal":"aal2"}',true);
select test.ok(public.ka_is_admin(),'AAL2 verified admin permitted');
select test.ok(not public.ka_operator_mfa_required(),'AAL2 no extra MFA');
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000072',true);
select test.ok(not public.ka_is_admin(),'AAL2 customer not admin');
select test.ok(not public.ka_operator_mfa_required(),'customer not provisioned operator');
reset role;
update public.ka_generation_settings set enabled=true;
set local role authenticated;
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000071',true);
select test.ok(public.ka_release_state()='blocked','free external generation blocks release');
select test.ok(not public.ka_is_admin(),'blocked release denies privileged access');
rollback;

\set ON_ERROR_STOP on
begin;
insert into auth.users values ('00000000-0000-0000-0000-000000000041',now()),
('00000000-0000-0000-0000-000000000042',now()),('00000000-0000-0000-0000-000000000043',now());
insert into public.ka_admins(user_id) values('00000000-0000-0000-0000-000000000043');
create schema test;
create function test.ok(value boolean,label text) returns void language plpgsql as $$
begin if value is distinct from true then raise exception 'FAIL: %',label; end if;
raise notice 'PASS: %',label; end $$;
create function test.denied(stmt text,expected_state text,label text) returns void language plpgsql as $$
begin execute stmt; raise exception 'FAIL: %',label;
exception when others then if sqlstate<>expected_state then raise; end if;
raise notice 'PASS: %',label; end $$;
grant usage on schema test to authenticated,anon;
grant execute on all functions in schema test to authenticated,anon;
select test.ok(ka_private.valid_reference_groups('Text [1, 4]',4),'grouped references validated');
select test.ok(not ka_private.valid_reference_groups('Text [1] [2, 9]',4),'invalid grouped references rejected');
select test.ok(not ka_private.valid_reference_groups('Text [1] [9-10]',4),'malformed numeric reference rejected');
set local role anon;
select test.ok(not has_function_privilege(current_user,'public.ka_privacy_export(text,integer)','EXECUTE'),'anonymous privacy export denied');
select test.ok(not has_function_privilege(current_user,'public.ka_admin_activate_paid(uuid,text,integer)','EXECUTE'),'anonymous activation denied');
reset role;
set local role authenticated;
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000041',true);
select public.ka_enroll('Commercial A') as a \gset
select test.ok(public.ka_commercial_status()->>'enabled'='false','billing disabled by default');
select public.ka_privacy_request('access_export') as ra \gset
select test.ok(public.ka_privacy_request('access_export')=:'ra'::uuid,'duplicate open request idempotent');
select test.ok(not has_table_privilege(current_user,'public.ka_privacy_requests','UPDATE'),'privacy request direct writes denied');
select test.denied(format('select public.ka_admin_activate_paid(%L,%L,9900)',:'a','pay_test1'),'42501','owner cannot grant paid access');
select test.denied(format('select public.ka_privacy_admin_update(%L,%L)',:'ra','resolved'),'42501','owner cannot resolve own request');
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000042',true);
select public.ka_enroll('Commercial B') as b \gset
select test.ok(jsonb_array_length(public.ka_privacy_mine())=0,'no cross-account privacy request read');
select test.ok(public.ka_privacy_export('account',0)->0->>'name'='Commercial B','B export limited to own account');
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000043',true);
select public.ka_admin_set_status(:'a','approved');
select public.ka_admin_set_status(:'b','approved');
select test.denied(format('select public.ka_admin_activate_paid(%L,%L,9900)',:'a','pay_test1'),'22023','operator cannot activate while billing off');
select test.ok(jsonb_array_length(public.ka_privacy_admin_list(0))=1,'admin metadata queue');
select test.ok(public.ka_privacy_admin_update(:'ra','in_progress'),'request review starts');
select test.ok(public.ka_privacy_admin_update(:'ra','resolved'),'request marked resolved by operator');
reset role;
update public.ka_commercial_settings set billing_enabled=true,starter_price_cents=9900;
set local role authenticated;
select test.denied(format('select public.ka_admin_activate_paid(%L,%L,9800)',:'a','pay_test1'),'22023','incorrect payment amount denied');
select test.ok(public.ka_admin_activate_paid(:'a','pay_test1',9900),'verified operator records paid period');
select test.ok(not public.ka_admin_activate_paid(:'b','pay_test1',9900),'duplicate receipt across accounts denied');
select test.denied(format('select public.ka_admin_activate_paid(%L,%L,9900)',:'a','pay_test2'),'22023','active paid period not overwritten');
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000041',true);
select test.ok(public.ka_my_account()->>'plan'='starter','paid plan recorded');
select test.ok(public.ka_my_account()->>'access_granted'='true','paid access authorized');
select public.ka_workspace_add(:'a','private-a.txt',repeat('a',64),10,'[{"content":"private A","page":null}]');
select public.ka_workspace_reserve(:'a','40000000-0000-0000-0000-000000000041','Private history');
select public.ka_workspace_finish(:'a','40000000-0000-0000-0000-000000000041','{}',false);
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000042',true);
select test.ok(jsonb_array_length(public.ka_privacy_export('excerpts',0))=0,'B export cannot read A content');
select test.ok(jsonb_array_length(public.ka_privacy_export('queries',0))=0,'B export cannot read A history');
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000043',true);
select test.ok(public.ka_admin_pause_paid(:'a','paused'),'operator pauses paid access');
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000041',true);
select test.ok(public.ka_my_account()->>'access_granted'='false','paused account loses workspace access');
select test.ok(public.ka_privacy_export('excerpts',0)->0->>'content'='private A','paused owner may export own data');
select test.ok(public.ka_privacy_clear_history()=1,'paused owner may delete personal history');
select test.ok(jsonb_array_length(public.ka_privacy_export('queries',0))=0,'history removed after deletion');
select test.ok(jsonb_array_length(public.ka_privacy_export('usage',0))=2,'usage retained after history deletion');
select test.ok(public.ka_privacy_mine()->0->>'state'='resolved','owner sees request status');
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000043',true);
select test.ok(public.ka_admin_pause_paid(:'a','active'),'operator resumes existing paid period');
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000041',true);
select test.ok(public.ka_my_account()->>'access_granted'='true','resumed account regains access');
rollback;

-- Run release interlocks in the same disposable CI database after 006.
\ir ../../migrations/007_controlled_release.sql
\ir release.sql

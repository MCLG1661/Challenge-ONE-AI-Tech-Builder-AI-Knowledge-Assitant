\set ON_ERROR_STOP on
-- Run only against the disposable PostgreSQL CI fixture, never production.
begin;
insert into auth.users values
 ('00000000-0000-0000-0000-000000000001',now()),
 ('00000000-0000-0000-0000-000000000002',now()),
 ('00000000-0000-0000-0000-000000000003',now()),
 ('00000000-0000-0000-0000-000000000004',null);
insert into public.ka_admins(user_id) values('00000000-0000-0000-0000-000000000003');
create schema test;
create function test.ok(value boolean, label text) returns void language plpgsql as $$
begin
  if value is distinct from true then raise exception 'FAIL: %',label; end if;
  raise notice 'PASS: %',label;
end; $$;
grant usage on schema test to anon,authenticated;
grant execute on function test.ok(boolean,text) to anon,authenticated;

set local role anon;
select test.ok(not has_function_privilege(current_user,'public.ka_enroll(text)','EXECUTE'),'anonymous cannot enroll');
select test.ok(not has_table_privilege(current_user,'public.ka_documents','SELECT'),'anonymous cannot read documents');
reset role;

set local role authenticated;
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000004',true);
do $$ begin
  perform public.ka_enroll('Unverified');
  raise exception 'FAIL: unverified enrollment allowed';
exception when insufficient_privilege then raise notice 'PASS: unverified enrollment denied'; end $$;

select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',true);
select public.ka_enroll('Account A') as acct_a \gset
select test.ok(public.ka_enroll('Changed name')=:'acct_a'::uuid,'idempotent enrollment');
select test.ok(public.ka_my_account()->>'name'='Account A','enrollment does not overwrite account');
select test.ok(public.ka_my_account()->>'status'='pending','pending by default');
select test.ok(public.ka_my_account()->>'access_granted'='false','pending access denied');
select test.ok(not public.ka_is_admin(),'ordinary user not admin');
select test.ok((select count(*) from public.ka_accounts)=0,'pending RLS denies account listing');
do $$ begin
  perform public.ka_admin_list(0);
  raise exception 'FAIL: ordinary user admin list allowed';
exception when insufficient_privilege then raise notice 'PASS: ordinary user admin list denied'; end $$;
do $$ begin
  perform public.ka_admin_set_status((public.ka_my_account()->>'id')::uuid,'approved');
  raise exception 'FAIL: self approval allowed';
exception when insufficient_privilege then raise notice 'PASS: self approval denied'; end $$;
select test.ok(not has_table_privilege(current_user,'public.ka_accounts','UPDATE'),'direct account modification denied');
select test.ok(not has_table_privilege(current_user,'public.ka_admins','INSERT'),'direct role escalation denied');
select test.ok(not has_table_privilege(current_user,'public.ka_usage_events','INSERT'),'usage forgery denied');

select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000002',true);
select public.ka_enroll('Account B') as acct_b \gset
select test.ok(public.ka_my_account()->>'id'=:'acct_b','own account RPC only');

select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000003',true);
select test.ok(public.ka_is_admin(),'operator recognized');
select test.ok(jsonb_array_length(public.ka_admin_list(0))=2,'operator sees account metadata');
select test.ok(public.ka_admin_set_status(:'acct_a','approved'),'approve A');
select test.ok(public.ka_admin_set_status(:'acct_b','approved'),'approve B');
select test.ok(not public.ka_admin_set_status(:'acct_b','approved'),'duplicate approval idempotent');
select test.ok((select count(*) from public.ka_documents)=0,'operator no document read bypass');

reset role;
select test.ok((select count(*) from public.ka_admin_audit)=2,'approval audit entries');
select test.ok((select trial_ends_at-current_period_start=interval '168 hours' 
  and current_period_end=trial_ends_at from public.ka_subscriptions where account_id=:'acct_a'),
  'first approval starts exactly seven days (168 hours) of free trial');
select trial_ends_at as trial_a from public.ka_subscriptions where account_id=:'acct_a' \gset
insert into public.ka_documents(id,account_id,uploaded_by,original_name,mime_type,storage_path,bytes,sha256,status)
values ('10000000-0000-0000-0000-000000000001',:'acct_a','00000000-0000-0000-0000-000000000001','same.txt','text/plain',:'acct_a'||'/10000000-0000-0000-0000-000000000001',4,repeat('a',64),'ready'),
       ('10000000-0000-0000-0000-000000000002',:'acct_b','00000000-0000-0000-0000-000000000002','same.txt','text/plain',:'acct_b'||'/10000000-0000-0000-0000-000000000002',4,repeat('a',64),'ready');
insert into public.ka_document_chunks(account_id,document_id,ordinal,content)
values (:'acct_a','10000000-0000-0000-0000-000000000001',0,'private A'),
       (:'acct_b','10000000-0000-0000-0000-000000000002',0,'private B');
do $$
declare a uuid;
begin
  select account_id into a from public.ka_documents where id='10000000-0000-0000-0000-000000000001';
  insert into public.ka_document_chunks(account_id,document_id,ordinal,content)
  values(a,'10000000-0000-0000-0000-000000000002',1,'cross tenant');
  raise exception 'FAIL: cross-tenant chunk accepted';
exception when foreign_key_violation then raise notice 'PASS: cross-tenant foreign key rejected'; end $$;
insert into public.ka_queries(account_id,user_id,question,status)
values (:'acct_a','00000000-0000-0000-0000-000000000001','question A','local_only'),
       (:'acct_b','00000000-0000-0000-0000-000000000002','question B','local_only');
insert into public.ka_usage_events(account_id,user_id,event_type,period_start)
values (:'acct_a','00000000-0000-0000-0000-000000000001','query',current_date),
       (:'acct_b','00000000-0000-0000-0000-000000000002','query',current_date);

set local role authenticated;
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',true);
select test.ok(public.ka_my_account()->>'access_granted'='true','approved A eligible');
select test.ok((select count(*) from public.ka_documents)=1,'A sees one document');
select test.ok((select count(*) from public.ka_documents where account_id=:'acct_b')=0,'A cannot read B documents');
select test.ok((select content from public.ka_document_chunks)='private A','A cannot read B chunks');
select test.ok((select question from public.ka_queries)='question A','A cannot read B query');
select test.ok((select count(*) from public.ka_usage_events)=1,'A cannot read B usage');
select test.ok(not has_table_privilege(current_user,'public.ka_document_chunks','INSERT'),'A cannot insert arbitrary chunks');
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000002',true);
select test.ok((select content from public.ka_document_chunks)='private B','B cannot read A chunks');

select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000003',true);
select test.ok((select count(*) from public.ka_documents)=0,'admin cannot access customer documents after upload');
select test.ok(public.ka_admin_set_status(:'acct_a','blocked'),'block A');
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',true);
select test.ok((select count(*) from public.ka_documents)=0,'blocked A has no access');
select test.ok(public.ka_my_account()->>'status'='blocked','blocked A sees own status');
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000003',true);
select test.ok(public.ka_admin_set_status(:'acct_a','approved'),'reapprove A');
reset role;
select test.ok((select trial_ends_at from public.ka_subscriptions where account_id=:'acct_a')=:'trial_a'::timestamptz,'reapproval never resets trial');
select test.ok((select count(*) from public.ka_admin_audit)=4,'all state changes audited');
update public.ka_subscriptions set trial_ends_at=now()-interval '1 second' where account_id=:'acct_a';
set local role authenticated;
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',true);
select test.ok(public.ka_my_account()->>'access_granted'='false','expired trial denied');
select test.ok((select count(*) from public.ka_documents)=0,'expired trial cannot read documents');
reset role;
select test.ok((select not public from storage.buckets where id='ka-private'),'private bucket');
rollback;

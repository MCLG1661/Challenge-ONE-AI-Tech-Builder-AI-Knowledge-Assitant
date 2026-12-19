\set ON_ERROR_STOP on
begin;
insert into auth.users values
 ('00000000-0000-0000-0000-000000000011',now()),
 ('00000000-0000-0000-0000-000000000012',now()),
 ('00000000-0000-0000-0000-000000000013',now());
insert into public.ka_admins(user_id) values('00000000-0000-0000-0000-000000000013');
create schema test;
create function test.ok(value boolean,label text) returns void language plpgsql as $$
begin if value is distinct from true then raise exception 'FAIL: %',label; end if;
raise notice 'PASS: %',label; end $$;
grant usage on schema test to anon,authenticated;
grant execute on function test.ok(boolean,text) to anon,authenticated;
set local role anon;
select test.ok(not has_function_privilege(current_user,'public.ka_workspace_add(uuid,text,text,bigint,jsonb)','EXECUTE'),'anonymous upload denied');
select test.ok(not has_function_privilege(current_user,'public.ka_workspace_reserve(uuid,uuid,text)','EXECUTE'),'anonymous reservation denied');
reset role;
set local role authenticated;
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000011',true);
select public.ka_enroll('Workspace A') as a \gset
do $$ begin
  perform public.ka_workspace_usage((public.ka_my_account()->>'id')::uuid);
  raise exception 'FAIL: pending access allowed';
exception when insufficient_privilege then raise notice 'PASS: pending workspace denied'; end $$;
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000012',true);
select public.ka_enroll('Workspace B') as b \gset
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000013',true);
select public.ka_admin_set_status(:'a','approved');
select public.ka_admin_set_status(:'b','approved');
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000011',true);
select public.ka_workspace_add(:'a','same.txt',repeat('a',64),10,'[{"content":"private A","page":null}]')->>'id' as da \gset
select test.ok(public.ka_workspace_add(:'a','same.txt',repeat('a',64),10,'[{"content":"private A","page":null}]')->>'created'='false','duplicate upload is idempotent');
select test.ok(public.ka_workspace_usage(:'a')->>'documents_used'='1','document count reflects persistent row');
select test.ok((public.ka_workspace_library(:'a')->0->>'content')='private A','A reads its extracted text');
select (public.ka_workspace_library(:'a')->0->>'chunk_id') as ca \gset
select test.ok(not has_table_privilege(current_user,'public.ka_documents','INSERT'),'direct document writes denied');
select test.ok(not has_table_privilege(current_user,'public.ka_queries','INSERT'),'direct history writes denied');
do $$ begin
  perform public.ka_workspace_add((public.ka_my_account()->>'id')::uuid,'bad.exe',repeat('f',64),10,'[{"content":"x","page":null}]');
  raise exception 'FAIL: invalid extension';
exception when invalid_parameter_value then raise notice 'PASS: invalid extension denied'; end $$;
do $$ begin
  perform public.ka_workspace_add((public.ka_my_account()->>'id')::uuid,'bad.pdf',repeat('f',64),10,'[{"content":"x","page":151}]');
  raise exception 'FAIL: invalid page';
exception when invalid_parameter_value then raise notice 'PASS: invalid page denied'; end $$;
do $$ begin
  perform public.ka_workspace_add((public.ka_my_account()->>'id')::uuid,'oversize.txt',repeat('f',64),5000001,'[{"content":"x","page":null}]');
  raise exception 'FAIL: oversized source';
exception when invalid_parameter_value then raise notice 'PASS: oversized source denied'; end $$;
do $$ begin
  perform public.ka_workspace_add((public.ka_my_account()->>'id')::uuid,'empty.txt',repeat('f',64),1,'[]');
  raise exception 'FAIL: empty chunks';
exception when invalid_parameter_value then raise notice 'PASS: empty chunks denied'; end $$;
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000012',true);
select public.ka_workspace_add(:'b','same.txt',repeat('a',64),10,'[{"content":"private B","page":null}]')->>'id' as db \gset
select (public.ka_workspace_library(:'b')->0->>'chunk_id') as cb \gset
select test.ok(:'da'<>:'db','same hash allowed in different tenants');
select test.ok((public.ka_workspace_library(:'b')->0->>'content')='private B','B sees only own text');
select set_config('test.foreign_account',:'a',true);
do $$ begin
  perform public.ka_workspace_library(current_setting('test.foreign_account')::uuid);
  raise exception 'FAIL: cross-tenant library access';
exception when insufficient_privilege then raise notice 'PASS: cross-tenant library denied'; end $$;
do $$ begin
  perform public.ka_workspace_add(current_setting('test.foreign_account')::uuid,'attack.txt',repeat('f',64),10,'[{"content":"x","page":null}]');
  raise exception 'FAIL: cross-tenant upload';
exception when insufficient_privilege then raise notice 'PASS: cross-tenant upload denied'; end $$;
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000011',true);
select test.ok(public.ka_workspace_reserve(:'a','10000000-0000-0000-0000-000000000011','Query A'),'A reservation succeeds');
select test.ok(not public.ka_workspace_reserve(:'a','10000000-0000-0000-0000-000000000011','Query A'),'repeat reservation does not authorize re-execution');
select test.ok(public.ka_workspace_usage(:'a')->>'queries_used'='1','one usage event after retry');
select set_config('test.foreign_chunk',:'cb',true);
do $$ begin
  perform public.ka_workspace_finish((public.ka_my_account()->>'id')::uuid,
    '10000000-0000-0000-0000-000000000011',array[current_setting('test.foreign_chunk')::uuid],false);
  raise exception 'FAIL: cross-tenant source';
exception when invalid_parameter_value then raise notice 'PASS: cross-tenant source denied'; end $$;
select test.ok(public.ka_workspace_finish(:'a','10000000-0000-0000-0000-000000000011',array[:'ca'::uuid],false)->0->>'name'='same.txt','verified citation metadata');
select test.ok(public.ka_workspace_history(:'a',0)->0->>'status'='local_only','history completed');
do $$ begin
  perform public.ka_workspace_finish((public.ka_my_account()->>'id')::uuid,
    '10000000-0000-0000-0000-000000000011','{}',false);
  raise exception 'FAIL: duplicate completion';
exception when insufficient_privilege then raise notice 'PASS: duplicate completion denied'; end $$;
select test.ok(public.ka_workspace_reserve(:'a','10000000-0000-0000-0000-000000000012','Failure'),'second reservation succeeds');
select public.ka_workspace_finish(:'a','10000000-0000-0000-0000-000000000012','{}',true);
select test.ok(public.ka_workspace_usage(:'a')->>'queries_used'='2','failed attempt remains counted');
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000012',true);
select test.ok(jsonb_array_length(public.ka_workspace_history(:'b',0))=0,'B cannot read A history');
select test.ok(not public.ka_workspace_delete(:'b',:'da'),'B cannot delete A document');
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000013',true);
select public.ka_admin_set_status(:'a','blocked');
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000011',true);
do $$ begin
  perform public.ka_workspace_reserve((public.ka_my_account()->>'id')::uuid,
   '10000000-0000-0000-0000-000000000013','Blocked');
  raise exception 'FAIL: blocked reservation';
exception when insufficient_privilege then raise notice 'PASS: blocked reservation denied'; end $$;
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000013',true);
select public.ka_admin_set_status(:'a','approved');
reset role;
update public.ka_plans set monthly_queries=2,max_documents=1 where code='trial';
set local role authenticated;
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000011',true);
do $$ begin
  perform public.ka_workspace_reserve((public.ka_my_account()->>'id')::uuid,
    '10000000-0000-0000-0000-000000000014','Over limit');
  raise exception 'FAIL: quota not enforced';
exception when raise_exception then
  if sqlerrm<>'query_limit' then raise; end if;
  raise notice 'PASS: quota exhausted';
end $$;
do $$ begin
  perform public.ka_workspace_add((public.ka_my_account()->>'id')::uuid,'second.txt',repeat('b',64),10,'[{"content":"x","page":null}]');
  raise exception 'FAIL: document max not enforced';
exception when raise_exception then
  if sqlerrm<>'document_limit' then raise; end if;
  raise notice 'PASS: document quota exhausted';
end $$;
select test.ok(public.ka_workspace_delete(:'a',:'da'),'owner deletes document');
select test.ok(jsonb_array_length(public.ka_workspace_library(:'a'))=0,'excerpts removed');
select test.ok(jsonb_array_length(public.ka_workspace_history(:'a',0))=1,'history referencing deleted document removed');
select test.ok(public.ka_workspace_usage(:'a')->>'queries_used'='2','deletion does not refund quota');
reset role;
select test.ok((select count(*) from public.ka_document_chunks where account_id=:'a')=0,'chunks physically deleted');
rollback;

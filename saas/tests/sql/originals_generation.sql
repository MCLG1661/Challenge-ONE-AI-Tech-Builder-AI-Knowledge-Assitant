\set ON_ERROR_STOP on
begin;
insert into auth.users values
 ('00000000-0000-0000-0000-000000000031',now()),
 ('00000000-0000-0000-0000-000000000032',now()),
 ('00000000-0000-0000-0000-000000000033',now());
insert into public.ka_admins values('00000000-0000-0000-0000-000000000033');
create schema test;
create function test.ok(value boolean,label text) returns void language plpgsql as $$
begin if value is distinct from true then raise exception 'FAIL: %',label; end if;
raise notice 'PASS: %',label; end $$;
create function test.denied(stmt text,expected_state text,label text) returns void language plpgsql as $$
begin
 execute stmt;
 raise exception 'FAIL: %',label;
exception when others then
 if sqlstate<>expected_state then raise; end if;
 raise notice 'PASS: %',label;
end $$;
grant usage on schema test to authenticated;
grant execute on all functions in schema test to authenticated;
set local role authenticated;
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000031',true);
select public.ka_enroll('Original A') as a \gset
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000032',true);
select public.ka_enroll('Original B') as b \gset
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000033',true);
select public.ka_admin_set_status(:'a','approved');
select public.ka_admin_set_status(:'b','approved');
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000031',true);
select public.ka_workspace_add(:'a','a.txt',repeat('a',64),10,'[{"content":"synthetic A","page":null}]')->>'id' as da \gset
select public.ka_workspace_library(:'a')->0->>'chunk_id' as ca \gset
select test.denied(format('select public.ka_original_reserve(%L,%L)',:'a',:'da'),'42501','originals disabled by default');
select test.ok(not has_table_privilege(current_user,'public.ka_original_settings','UPDATE'),'original config private');
select test.ok(not has_table_privilege(current_user,'public.ka_originals','INSERT'),'original reservation metadata not directly writable');
reset role;
update public.ka_original_settings set enabled=true;
set local role authenticated;
select public.ka_original_reserve(:'a',:'da')->>'path' as path \gset
select test.ok(public.ka_original_reserve(:'a',:'da')->>'path'=:'path','same reservation path');
select test.denied(format('select public.ka_original_confirm(%L,%L)',:'a',:'da'),'22023','cannot confirm missing object');
select set_config('test.storage_operation','storage.object.upload',true);
select test.denied(format('insert into storage.objects values (%L,%L,%L,%L)', 'ka-private',:'path'||'x','00000000-0000-0000-0000-000000000031','{"size":10}'),'42501','arbitrary upload path denied');
-- Synthetic storage metadata created by fixture ONLY, not by real app.
insert into storage.objects values('ka-private',:'path','00000000-0000-0000-0000-000000000031','{"size":9}');
select test.denied(format('select public.ka_original_confirm(%L,%L)',:'a',:'da'),'22023','provider size mismatch denied');
reset role;
update storage.objects set metadata='{"size":10}' where name=:'path';
set local role authenticated;
select set_config('test.storage_operation','storage.object.get_authenticated',true);
select test.ok((select count(*)=1 from storage.objects where name=:'path'),'uploader authenticated download allowed');
select test.ok(public.ka_original_confirm(:'a',:'da'),'provider metadata confirmed');
select set_config('test.storage_operation','storage.object.sign',true);
select test.ok((select count(*)=0 from storage.objects where name=:'path'),'signed URL operation denied');
select set_config('test.storage_operation','storage.object.get_authenticated',true);
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000032',true);
select test.ok((select count(*)=0 from storage.objects where name=:'path'),'cross-tenant download denied');
select test.denied(format('select public.ka_original_reserve(%L,%L)',:'a',:'da'),'42501','cross-tenant reservation denied');
select public.ka_workspace_add(:'b','b.txt',repeat('b',64),10,'[{"content":"synthetic B","page":null}]')->>'id' as db \gset
select public.ka_workspace_library(:'b')->0->>'chunk_id' as cb \gset
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000031',true);
select test.denied(format('select public.ka_workspace_delete(%L,%L)',:'a',:'da'),'22023','document deletion cannot bypass original');
select set_config('test.storage_operation','storage.object.delete_many',true);
with gone as (delete from storage.objects where name=:'path' returning name)
 select test.ok(count(*)=0,'unreserved deletion denied') from gone;
-- Generation tests, same A and B data. Dummy test gate only.
select '30000000-0000-0000-0000-000000000031' as q1,'30000000-0000-0000-0000-000000000032' as q2,'30000000-0000-0000-0000-000000000033' as q3 \gset
select public.ka_workspace_reserve(:'a',:'q1','Question A');
select public.ka_workspace_finish(:'a',:'q1',array[:'ca'::uuid],false);
select test.denied(format('select public.ka_generation_reserve(%L,%L,%L,true)',:'a',:'q1',repeat('a',64)),'42501','Gemini disabled by default');
select test.ok(not has_table_privilege(current_user,'public.ka_generation_settings','UPDATE'),'generation settings not writable');
reset role;
update public.ka_generation_settings set enabled=true,gate_sha256=encode(sha256(convert_to(repeat('a',64),'UTF8')),'hex'),global_daily_limit=2,user_daily_limit=1;
set local role authenticated;
select test.denied(format('select public.ka_generation_reserve(%L,%L,%L,true)',:'a',:'q1',repeat('b',64)),'42501','wrong gateway credential denied');
select test.denied(format('select public.ka_generation_reserve(%L,%L,%L,false)',:'a',:'q1',repeat('a',64)),'42501','no consent denied');
select public.ka_generation_reserve(:'a',:'q1',repeat('a',64),true) as permit \gset
select test.ok((:'permit'::jsonb->'chunks'->0->>3)='synthetic A','database sends only authorized excerpt');
select test.denied(format('select public.ka_generation_reserve(%L,%L,%L,true)',:'a',:'q1',repeat('a',64)),'22023','repeat generation denied');
select test.denied(format('select public.ka_generation_finish(%L,%L,%L,%L,false)',:'a',:'q1',repeat('b',64),'Answer [1]'),'42501','wrong completion credential denied');
select test.denied(format('select public.ka_generation_finish(%L,%L,%L,%L,false)',:'a',:'q1',repeat('a',64),'Answer [1] [2]'),'22023','out-of-range reference denied');
select test.ok(public.ka_generation_finish(:'a',:'q1',repeat('a',64),'Answer [1]',false),'valid generated answer registered');
select test.ok(public.ka_workspace_history(:'a',0)->0->>'answer'='Answer [1]','generated answer in individual history');
select public.ka_workspace_reserve(:'a',:'q3','Question A 2');
select public.ka_workspace_finish(:'a',:'q3',array[:'ca'::uuid],false);
select test.denied(format('select public.ka_generation_reserve(%L,%L,%L,true)',:'a',:'q3',repeat('a',64)),'P0001','individual daily cap enforced');
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000032',true);
select test.ok(jsonb_array_length(public.ka_workspace_history(:'b',0))=0,'B cannot read generated history of A');
select public.ka_workspace_reserve(:'b',:'q2','Question B');
select public.ka_workspace_finish(:'b',:'q2',array[:'cb'::uuid],false);
select public.ka_generation_reserve(:'b',:'q2',repeat('a',64),true);
select test.ok(public.ka_generation_finish(:'b',:'q2',repeat('a',64),null,true),'provider failure accounted');
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000031',true);
select test.ok(public.ka_original_begin_delete(:'a',:'da')=:'path','owner authorizes deletion');
select test.denied(format('select public.ka_original_complete_delete(%L,%L)',:'a',:'da'),'22023','object must be absent before completing');
select set_config('test.storage_operation','storage.object.delete_many',true);
with gone as (delete from storage.objects where name=:'path' returning name)
 select test.ok(count(*)=1,'authorized object deletion') from gone;
select test.ok(public.ka_original_complete_delete(:'a',:'da'),'absence confirmed');
select test.ok(public.ka_workspace_delete(:'a',:'da'),'document deletion allowed after original removal');
reset role;
select test.ok((select count(*)=2 from public.ka_generation_attempts),'generation attempts retained after history deletion');
-- Raise individual cap; global cap still prevents additional consumption.
update public.ka_generation_settings set user_daily_limit=3;
set local role authenticated;
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000032',true);
select public.ka_workspace_reserve(:'b',:'q3','Question B 2');
select public.ka_workspace_finish(:'b',:'q3',array[:'cb'::uuid],false);
select test.denied(format('select public.ka_generation_reserve(%L,%L,%L,true)',:'b',:'q3',repeat('a',64)),'P0001','global daily cap enforced despite history deletion');
rollback;

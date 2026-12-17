-- Disabled by default. Provider work can only be reserved by the authenticated
-- user's server-side app with a separate, high-entropy gateway credential.
begin;
create table public.ka_generation_settings (
 singleton boolean primary key default true check(singleton),
 enabled boolean not null default false,
 gate_sha256 text check(gate_sha256 is null or gate_sha256~'^[0-9a-f]{64}$'),
 global_daily_limit integer not null default 0 check(global_daily_limit between 0 and 100),
 user_daily_limit integer not null default 5 check(user_daily_limit between 0 and 10)
);
insert into public.ka_generation_settings default values;
alter table public.ka_generation_settings enable row level security;
revoke all on public.ka_generation_settings from public,anon,authenticated;

-- Keep attempts even when linked history is deleted, so deletion cannot refund
-- a global or personal cap. No content stored here.
create table public.ka_generation_attempts (
 query_id uuid primary key,
 account_id uuid not null,
 user_id uuid not null,
 status text not null default 'reserved' check(status in ('reserved','success','error')),
 created_at timestamptz not null default now(),
 finished_at timestamptz
);
alter table public.ka_generation_attempts enable row level security;
revoke all on public.ka_generation_attempts from public,anon,authenticated;
create index ka_generation_daily on public.ka_generation_attempts(created_at,user_id);
create index ka_generation_account on public.ka_generation_attempts(account_id,created_at);

create function ka_private.gate_matches(secret text, expected text)
returns boolean language sql immutable set search_path=''
as $$select coalesce(char_length(secret)=64 and secret~'^[0-9a-f]{64}$'
  and encode(sha256(convert_to(secret,'UTF8')),'hex')=expected,false)$$;
revoke all on function ka_private.gate_matches(text,text) from public,anon,authenticated;

-- One attempt per successful local retrieval. A singleton row lock serializes
-- global reservations across accounts. Account lock serializes account status.
create function ka_private.generation_reserve(aid uuid,rid uuid,gate_secret text,consent boolean)
returns jsonb language plpgsql security definer set search_path=''
as $$
declare cfg public.ka_generation_settings%rowtype; q public.ka_queries%rowtype;
        chunks jsonb; n integer; period_start_at timestamptz; period_end_at timestamptz;
        account_limit integer; utc_day timestamptz:=date_trunc('day',now() at time zone 'UTC') at time zone 'UTC';
begin
 perform ka_private.lock_workspace(aid);
 select * into cfg from public.ka_generation_settings where singleton for update;
 if not cfg.enabled or not ka_private.gate_matches(gate_secret,cfg.gate_sha256)
    or consent is distinct from true then raise exception 'generation_denied' using errcode='42501'; end if;
 select * into q from public.ka_queries where id=rid and account_id=aid
   and user_id=ka_private.verified_user() and status='local_only';
 if not found or jsonb_array_length(q.source_refs) not between 1 and 5
   then raise exception 'invalid_query' using errcode='22023'; end if;
 if exists(select 1 from public.ka_generation_attempts where query_id=rid)
   then raise exception 'generation_already_reserved' using errcode='22023'; end if;
 select s.current_period_start,s.current_period_end,p.monthly_queries
 into period_start_at,period_end_at,account_limit from public.ka_subscriptions s
 join public.ka_plans p on p.code=s.plan_code where s.account_id=aid;
 if (select count(*) from public.ka_generation_attempts where created_at>=utc_day)>=cfg.global_daily_limit
   or (select count(*) from public.ka_generation_attempts where user_id=q.user_id and created_at>=utc_day)>=cfg.user_daily_limit
   or (select count(*) from public.ka_generation_attempts where account_id=aid
       and created_at>=period_start_at and created_at<period_end_at)>=account_limit
   then raise exception 'generation_limit' using errcode='P0001'; end if;
 -- Read actual chunks again, not model or client-provided excerpts.
 select count(*),coalesce(jsonb_agg(jsonb_build_array(c.id,d.original_name,c.ordinal,c.content,c.page_number)
      order by x.ord),'[]'::jsonb) into n,chunks
 from jsonb_array_elements(q.source_refs) with ordinality x(ref,ord)
 join public.ka_document_chunks c on c.id=(x.ref->>'chunk_id')::uuid and c.account_id=aid
 join public.ka_documents d on (d.account_id,d.id)=(c.account_id,c.document_id) and d.status='ready';
 if n<>jsonb_array_length(q.source_refs) then raise exception 'sources_unavailable' using errcode='22023'; end if;
 insert into public.ka_generation_attempts(query_id,account_id,user_id) values(rid,aid,q.user_id);
 insert into public.ka_usage_events(account_id,user_id,event_type,period_start)
 values(aid,q.user_id,'generation',current_date);
 return jsonb_build_object('question',q.question,'chunks',chunks);
end $$;

create function ka_private.generation_finish(aid uuid,rid uuid,gate_secret text,answer_text text,failed boolean)
returns boolean language plpgsql security definer set search_path=''
as $$
declare cfg public.ka_generation_settings%rowtype; q public.ka_queries%rowtype; n integer;
begin
 perform ka_private.lock_workspace(aid);
 select * into cfg from public.ka_generation_settings where singleton;
 if not ka_private.gate_matches(gate_secret,cfg.gate_sha256) or failed is null
   then raise exception 'generation_denied' using errcode='42501'; end if;
 if not exists(select 1 from public.ka_generation_attempts where query_id=rid and account_id=aid
   and user_id=ka_private.verified_user() and status='reserved')
   then raise exception 'generation_not_reserved' using errcode='42501'; end if;
 select * into q from public.ka_queries where id=rid and account_id=aid and user_id=ka_private.verified_user()
   and status='local_only';
 if not found then raise exception 'invalid_query' using errcode='22023'; end if;
 if failed then
   if answer_text is not null then raise exception 'invalid_answer' using errcode='22023'; end if;
   update public.ka_generation_attempts set status='error',finished_at=now() where query_id=rid;
   return true;
 end if;
 if not cfg.enabled or answer_text is null or char_length(trim(answer_text))=0
   or octet_length(answer_text)>12000 or answer_text!~'\[[1-5]\]'
   then raise exception 'invalid_answer' using errcode='22023'; end if;
 n:=jsonb_array_length(q.source_refs);
 -- Bound numeric references. This is not factual or semantic verification.
 if exists(select 1 from regexp_matches(answer_text,'\[([0-9]+)\]','g') as m
    where char_length(m[1])<>1 or m[1]<'1' or m[1]>n::text)
   then raise exception 'invalid_citation' using errcode='22023'; end if;
 update public.ka_queries set status='success',answer=answer_text,model='gemini' where id=rid;
 update public.ka_generation_attempts set status='success',finished_at=now() where query_id=rid;
 return true;
end $$;

-- History now includes the generated answer only for the current user.
create or replace function ka_private.workspace_history(aid uuid,page_offset integer)
returns jsonb language plpgsql security definer set search_path=''
as $$
declare result jsonb;
begin
 if not ka_private.can_read_account(aid) then raise exception 'access_denied' using errcode='42501'; end if;
 if page_offset is null or page_offset<0 or page_offset>100000
  then raise exception 'invalid_offset' using errcode='22023'; end if;
 select coalesce(jsonb_agg(to_jsonb(q) order by q.created_at desc,q.id),'[]'::jsonb)
 into result from (select id,question,status,answer,source_refs,created_at
   from public.ka_queries where account_id=aid and user_id=ka_private.verified_user()
   order by created_at desc,id limit 20 offset page_offset) q;
 return result;
end $$;
revoke all on function ka_private.generation_reserve(uuid,uuid,text,boolean),
 ka_private.generation_finish(uuid,uuid,text,text,boolean) from public,anon,authenticated;
grant execute on function ka_private.generation_reserve(uuid,uuid,text,boolean),
 ka_private.generation_finish(uuid,uuid,text,text,boolean) to authenticated;
create function public.ka_generation_reserve(aid uuid,rid uuid,gate_secret text,consent boolean)
returns jsonb language sql security invoker set search_path=''
as $$select ka_private.generation_reserve(aid,rid,gate_secret,consent)$$;
create function public.ka_generation_finish(aid uuid,rid uuid,gate_secret text,answer_text text,failed boolean)
returns boolean language sql security invoker set search_path=''
as $$select ka_private.generation_finish(aid,rid,gate_secret,answer_text,failed)$$;
revoke all on function public.ka_generation_reserve(uuid,uuid,text,boolean),
 public.ka_generation_finish(uuid,uuid,text,text,boolean) from public,anon,authenticated;
grant execute on function public.ka_generation_reserve(uuid,uuid,text,boolean),
 public.ka_generation_finish(uuid,uuid,text,text,boolean) to authenticated;
commit;

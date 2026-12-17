#!/usr/bin/env bash
# Disposable database only; exercise two independent PostgreSQL sessions.
set -eu
psql -v ON_ERROR_STOP=1 <<'SQL'
insert into auth.users values
 ('00000000-0000-0000-0000-000000000021',now()),
 ('00000000-0000-0000-0000-000000000022',now());
insert into public.ka_admins(user_id) values('00000000-0000-0000-0000-000000000022');
update public.ka_plans set monthly_queries=1 where code='trial';
set role authenticated;
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000021',false);
select public.ka_enroll('Concurrent trial') as aid \gset
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000022',false);
select public.ka_admin_set_status(:'aid','approved');
SQL
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
reserve() {
  psql -v ON_ERROR_STOP=1 -v rid="$1" <<'SQL'
begin;
set local role authenticated;
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000021',true);
select public.ka_workspace_reserve((public.ka_my_account()->>'id')::uuid,:'rid','Concurrent query');
select pg_sleep(0.25);
commit;
SQL
}
reserve 20000000-0000-0000-0000-000000000001 >"$tmp/one" 2>&1 & p1=$!
reserve 20000000-0000-0000-0000-000000000002 >"$tmp/two" 2>&1 & p2=$!
s1=0; wait "$p1" || s1=$?
s2=0; wait "$p2" || s2=$?
if ! { { [ "$s1" -eq 0 ] && [ "$s2" -ne 0 ]; } || { [ "$s2" -eq 0 ] && [ "$s1" -ne 0 ]; }; }; then
  cat "$tmp/one" "$tmp/two"
  echo "FAIL: expected exactly one concurrent reservation"; exit 1
fi
grep -q 'query_limit' "$tmp/one" "$tmp/two"
psql -v ON_ERROR_STOP=1 <<'SQL'
do $$ begin
  if (select count(*) from public.ka_usage_events where event_type='query')<>1
    or (select count(*) from public.ka_queries where status='reserved')<>1 then
    raise exception 'FAIL: concurrent quota exceeded';
  end if;
  raise notice 'PASS: two concurrent requests with one remaining unit consume exactly one';
end $$;
SQL

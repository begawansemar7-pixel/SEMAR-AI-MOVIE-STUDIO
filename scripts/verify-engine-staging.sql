-- Run only immediately after migration against an approved empty Movie Studio staging queue.
-- All synthetic Auth/film/asset/job rows are inside an intentionally rolled-back subtransaction.
-- This tests live PostgreSQL behavior, not the external HTTP/Auth/Storage integration.
do $test$
declare
 a uuid := gen_random_uuid(); b uuid := gen_random_uuid();
 pa uuid := gen_random_uuid(); pb uuid := gen_random_uuid();
 asset uuid := gen_random_uuid(); plan uuid := gen_random_uuid(); render uuid := gen_random_uuid();
 expired uuid := gen_random_uuid(); request_plan uuid := gen_random_uuid();
 claimed public.semar_v21_jobs%rowtype;
 affected integer;
 digest text := repeat('a',64);
begin
 if exists(select 1 from semar_movie_v21.jobs) or exists(select 1 from semar_movie_v21.projects)
    or exists(select 1 from semar_movie_v21.assets) then
  raise exception 'Not an empty Movie Studio staging schema. Stop before testing a live queue.';
 end if;
 if exists(select 1 from pg_trigger t where t.tgrelid='auth.users'::regclass and not t.tgisinternal) then
  raise exception 'Custom auth triggers present. Review before synthetic user test.';
 end if;

 begin
  insert into auth.users(id) values (a),(b);
  execute 'set local role service_role';
  if current_user <> 'service_role' then raise exception 'Service role simulation failed'; end if;

  -- Exercise exact public API view names, insert defaults and owner predicates.
  insert into public.semar_v21_projects(id,owner_id,title,brief,duration_seconds,ratio,language)
   values(pa,a,'Synthetic film A','Test fixture only',12,'16:9','Indonesian'),
         (pb,b,'Synthetic film B','Test fixture only',12,'16:9','Indonesian');
  if (select count(*) from public.semar_v21_projects where owner_id=a) <> 1
     or exists(select 1 from public.semar_v21_projects where owner_id=a and id=pb)
     or not exists(select 1 from public.semar_v21_projects where id=pa and revision=0 and created_at is not null)
  then raise exception 'Project owner filter or default failed'; end if;

  insert into public.semar_v21_assets(id,owner_id,project_id,kind,name,object_key,sha256,bytes,mime,rights_basis)
   values(asset,a,pa,'image','synthetic test asset',a||'/'||pa||'/'||asset||'.png',digest,100,'image/png','original_demo_concept');
  begin
   insert into public.semar_v21_assets(id,owner_id,project_id,kind,name,object_key,sha256,bytes,mime,rights_basis)
    values(gen_random_uuid(),a,pb,'image','cross-owner fixture','cross-owner-test',digest,100,'image/png','original_demo_concept');
   raise exception 'Cross-owner asset relation accepted';
  exception when foreign_key_violation then null;
  end;

  insert into public.semar_v21_jobs(id,owner_id,project_id,kind,request_key,spec,status,stage)
   values(plan,a,pa,'plan',request_plan,'{}','queued','queued');
  begin
   insert into public.semar_v21_jobs(id,owner_id,project_id,kind,request_key,spec,status,stage)
    values(gen_random_uuid(),a,pa,'plan',request_plan,'{}','queued','queued');
   raise exception 'Duplicate request key accepted';
  exception when unique_violation then null;
  end;
  select * into claimed from public.semar_v21_claim(1800);
  if claimed.id is distinct from plan or claimed.status <> 'running' or claimed.lease_token is null then
   raise exception 'Plan claim failed';
  end if;
  if exists(select 1 from public.semar_v21_claim(1800)) then raise exception 'Job claimed twice'; end if;

  update public.semar_v21_jobs set stage='planning',updated_at=now()
   where id=plan and lease_token=claimed.lease_token and status='running' and lease_until>=extract(epoch from clock_timestamp());
  get diagnostics affected=row_count;
  if affected<>1 then raise exception 'Lease-scoped progress failed'; end if;
  update public.semar_v21_jobs set status='succeeded',stage='succeeded',result=jsonb_build_object('plan_digest',digest),lease_token=null,lease_until=null
   where id=plan and lease_token=claimed.lease_token and status='running';
  get diagnostics affected=row_count;
  if affected<>1 then raise exception 'Plan completion failed'; end if;

  begin
   update public.semar_v21_projects set approved_job_id=plan,approved_digest=digest where id=pb;
   raise exception 'Cross-owner approval relation accepted';
  exception when foreign_key_violation then null;
  end;
  update public.semar_v21_projects set approved_job_id=plan,approved_digest=digest,revision=1
   where owner_id=a and id=pa and revision=0;
  get diagnostics affected=row_count;
  if affected<>1 then raise exception 'Approval CAS failed'; end if;
  update public.semar_v21_projects set revision=1 where owner_id=a and id=pa and revision=0;
  get diagnostics affected=row_count;
  if affected<>0 then raise exception 'Stale revision accepted'; end if;

  insert into public.semar_v21_jobs(id,owner_id,project_id,kind,request_key,spec,status,stage)
   values(render,a,pa,'render',gen_random_uuid(),jsonb_build_object('approved_digest',digest),'queued','queued');
  select * into claimed from public.semar_v21_claim(1800);
  if claimed.id is distinct from render or claimed.status <> 'running' then raise exception 'Render claim failed'; end if;
  update public.semar_v21_jobs set status='succeeded',stage='succeeded',result='{"synthetic_db_test_only":true}',lease_token=null,lease_until=null
   where id=render and lease_token=claimed.lease_token and lease_until>=extract(epoch from clock_timestamp());
  get diagnostics affected=row_count;
  if affected<>1 then raise exception 'Render status transition failed'; end if;

  insert into public.semar_v21_jobs(id,owner_id,project_id,kind,request_key,spec,status,stage,lease_token,lease_until)
   values(expired,a,pa,'plan',gen_random_uuid(),'{}','running','claimed',gen_random_uuid(),extract(epoch from clock_timestamp())-60);
  if exists(select 1 from public.semar_v21_claim(1800)) then raise exception 'Expired job re-claimed'; end if;
  if not exists(select 1 from public.semar_v21_jobs where id=expired and status='reconciliation') then
   raise exception 'Expired lease reconciliation failed';
  end if;

  execute 'reset role';
  execute 'set local role anon';
  begin
   perform 1 from public.semar_v21_projects;
   raise exception 'Anon view read accepted';
  exception when insufficient_privilege then null; end;
  begin
   perform 1 from public.semar_v21_claim(1800);
   raise exception 'Anon claim accepted';
  exception when insufficient_privilege then null; end;
  execute 'reset role';

  execute 'set local role authenticated';
  begin
   perform 1 from public.semar_v21_jobs;
   raise exception 'Authenticated view read accepted';
  exception when insufficient_privilege then null; end;
  begin
   perform 1 from semar_movie_v21.assets;
   raise exception 'Authenticated private schema read accepted';
  exception when insufficient_privilege then null; end;
  begin
   insert into public.semar_v21_projects(id,owner_id,title,brief,duration_seconds,ratio,language)
   values(gen_random_uuid(),a,'Forbidden','Synthetic denied write',5,'16:9','Indonesian');
   raise exception 'Authenticated view write accepted';
  exception when insufficient_privilege then null; end;
  execute 'reset role';

  -- Intentional rollback of only the synthetic fixture subtransaction.
  raise exception using errcode='ZX001',message='rollback verified synthetic fixture';
 exception when sqlstate 'ZX001' then null;
 end;
 if exists(select 1 from auth.users where id in(a,b)) or
    exists(select 1 from semar_movie_v21.projects where id in(pa,pb)) or
    exists(select 1 from semar_movie_v21.jobs where id in(plan,render,expired))
    or exists(select 1 from semar_movie_v21.assets where id=asset)
 then raise exception 'Synthetic rows leaked'; end if;
end
$test$;
select 'PASS: live SQL service-role views, owner filter, composite FK, unique request, plan/render job claim, revision CAS, lease reconciliation, anon/auth blocks, fixture rollback' as result,
 (select count(*) from semar_movie_v21.projects) as project_rows,
 (select count(*) from semar_movie_v21.assets) as asset_rows,
 (select count(*) from semar_movie_v21.jobs) as job_rows;

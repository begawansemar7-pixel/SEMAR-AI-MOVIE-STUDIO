-- Shared staging variant: only for an approved SEMAR-Labs-Staging target.
-- Preflight: verify no semar_movie_v21 schema, public semar_v21_* objects or target bucket.
-- No global Data API configuration changes; public service-role-only compatibility views.
begin;
set local lock_timeout = '3s';
set local statement_timeout = '30s';

create schema semar_movie_v21;
revoke all on schema semar_movie_v21 from public, anon, authenticated;
grant usage on schema semar_movie_v21 to service_role;

create table semar_movie_v21.projects (
 id uuid primary key, owner_id uuid not null references auth.users(id),
 title text not null check (length(title) between 1 and 120),
 brief text not null check (length(brief) between 3 and 3000),
 duration_seconds integer not null check (duration_seconds between 1 and 90),
 ratio text not null check (ratio in ('16:9','9:16')),
 language text not null check (length(language) between 1 and 40),
 revision integer not null default 0 check (revision>=0),
 approved_job_id uuid, approved_digest text check (approved_digest is null or approved_digest ~ '^[a-f0-9]{64}$'),
 created_at timestamptz not null default now(),
 unique(owner_id,id),
 check ((approved_job_id is null)=(approved_digest is null))
);
create table semar_movie_v21.assets (
 id uuid primary key, owner_id uuid not null, project_id uuid not null,
 kind text not null check(kind in ('image','video','audio')),
 name text not null check(length(name) between 1 and 120),
 object_key text not null unique,
 sha256 text not null check(sha256 ~ '^[a-f0-9]{64}$'),
 bytes bigint not null check(bytes>0 and bytes<=26214400),
 mime text not null,
 rights_basis text not null check(rights_basis in ('user_attested_authorized','original_demo_concept')),
 metadata jsonb not null default '{}'::jsonb,
 created_at timestamptz not null default now(),
 foreign key(owner_id,project_id) references semar_movie_v21.projects(owner_id,id) on delete restrict
);
create table semar_movie_v21.jobs (
 id uuid primary key, owner_id uuid not null, project_id uuid not null,
 kind text not null check(kind in ('plan','render')),
 request_key uuid not null,
 spec jsonb not null check(jsonb_typeof(spec)='object'),
 status text not null check(status in ('queued','running','succeeded','failed','reconciliation','cancelled')),
 stage text not null,
 result jsonb, error text, lease_token uuid, lease_until double precision,
 created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
 unique(owner_id,request_key),unique(owner_id,project_id,id),
 foreign key(owner_id,project_id) references semar_movie_v21.projects(owner_id,id) on delete restrict,
 check(status<>'running' or (lease_token is not null and lease_until is not null)),
 check(status<>'succeeded' or result is not null)
);
alter table semar_movie_v21.projects add constraint semar_v21_approved_job_scope
 foreign key(owner_id,id,approved_job_id) references semar_movie_v21.jobs(owner_id,project_id,id) on delete restrict;
create index semar_v21_project_owner on semar_movie_v21.projects(owner_id,created_at desc);
create index semar_v21_asset_owner on semar_movie_v21.assets(owner_id,project_id,created_at desc);
create index semar_v21_job_owner on semar_movie_v21.jobs(owner_id,project_id,created_at desc);
create index semar_v21_queue_ready on semar_movie_v21.jobs(created_at,id) where status='queued';
create index semar_v21_queue_lease on semar_movie_v21.jobs(lease_until) where status='running';

alter table semar_movie_v21.projects enable row level security;
alter table semar_movie_v21.assets enable row level security;
alter table semar_movie_v21.jobs enable row level security;
-- Schema-private tables: existing clients remain untouched. RLS denies direct anon/auth access.
revoke all on semar_movie_v21.projects,semar_movie_v21.assets,semar_movie_v21.jobs from public,anon,authenticated;
grant select,insert,update,delete on semar_movie_v21.projects,semar_movie_v21.assets,semar_movie_v21.jobs to service_role;

-- Existing FastAPI adapter keeps the public REST endpoint names. The views are auto-updatable
-- and run with the caller's permissions, not the view owner's. No public grants.
create view public.semar_v21_projects with (security_invoker=true) as
 select * from semar_movie_v21.projects;
create view public.semar_v21_assets with (security_invoker=true) as
 select * from semar_movie_v21.assets;
create view public.semar_v21_jobs with (security_invoker=true) as
 select * from semar_movie_v21.jobs;
revoke all on public.semar_v21_projects,public.semar_v21_assets,public.semar_v21_jobs from public,anon,authenticated;
grant select,insert,update,delete on public.semar_v21_projects,public.semar_v21_assets,public.semar_v21_jobs to service_role;
-- No anon/authenticated RLS policies by design. Auth is verified server-side using Supabase Auth,
-- and every user-facing Data API query includes owner_id. A compromised service key remains privileged.

create function public.semar_v21_claim(p_lease_seconds integer)
returns setof public.semar_v21_jobs
language plpgsql security invoker
set search_path = ''
as $$
declare
 next_id uuid;
begin
 if p_lease_seconds not between 30 and 3600 then raise exception 'invalid lease duration'; end if;
 -- Unknown effects are never automatically retried, especially paid Model Hub work.
 update semar_movie_v21.jobs
 set status='reconciliation',stage='lease_expired',updated_at=now()
 where status='running' and lease_until<extract(epoch from clock_timestamp());
 select j.id into next_id
 from semar_movie_v21.jobs j where j.status='queued'
 order by j.created_at,j.id limit 1 for update skip locked;
 if next_id is null then return; end if;
 return query update semar_movie_v21.jobs j
 set status='running',stage='claimed',lease_token=gen_random_uuid(),
 lease_until=extract(epoch from clock_timestamp())+p_lease_seconds,updated_at=now()
 where j.id=next_id and j.status='queued' returning j.*;
end;
$$;
revoke execute on function public.semar_v21_claim(integer) from public,anon,authenticated;
grant execute on function public.semar_v21_claim(integer) to service_role;

insert into storage.buckets(id,name,public,file_size_limit,allowed_mime_types)
values('semar-engine-media-v21','semar-engine-media-v21',false,52428800,
array['image/png','image/jpeg','image/webp','video/mp4','audio/wav','audio/x-wav','audio/mpeg','audio/mp4','audio/x-m4a'])
;
do $$ begin
 if exists(select 1 from storage.buckets where id='semar-engine-media-v21' and public) then
  raise exception 'Existing SEMAR engine bucket is public. Review the project before migration.';
 end if;
end $$;
-- Preflight found no storage policies/buckets. No change is made to shared storage
-- grants or policies; private bucket plus no client policies deny direct client access.
-- Re-audit storage policies before adding any future broad permissive policy.
-- Storage limit is 50 MiB for shared staging; project-level limits may be lower.
-- Do not expose the project-wide service_role key. Logical isolation != credential isolation.
-- The migration is additive; never reset the shared database.
commit;

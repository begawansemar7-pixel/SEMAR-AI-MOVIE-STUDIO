-- Apply to a dedicated, approved staging project only. This is a migration source,
-- not a migration that has been applied remotely. Generate a migration using the Supabase CLI.
begin;

create table public.semar_v21_projects (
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
create table public.semar_v21_assets (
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
 foreign key(owner_id,project_id) references public.semar_v21_projects(owner_id,id) on delete restrict
);
create table public.semar_v21_jobs (
 id uuid primary key, owner_id uuid not null, project_id uuid not null,
 kind text not null check(kind in ('plan','render')),
 request_key uuid not null,
 spec jsonb not null check(jsonb_typeof(spec)='object'),
 status text not null check(status in ('queued','running','succeeded','failed','reconciliation','cancelled')),
 stage text not null,
 result jsonb, error text, lease_token uuid, lease_until double precision,
 created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
 unique(owner_id,request_key),unique(owner_id,project_id,id),
 foreign key(owner_id,project_id) references public.semar_v21_projects(owner_id,id) on delete restrict,
 check(status<>'running' or (lease_token is not null and lease_until is not null)),
 check(status<>'succeeded' or result is not null)
);
alter table public.semar_v21_projects add constraint semar_v21_approved_job_scope
 foreign key(owner_id,id,approved_job_id) references public.semar_v21_jobs(owner_id,project_id,id) on delete restrict;
create index semar_v21_project_owner on public.semar_v21_projects(owner_id,created_at desc);
create index semar_v21_asset_owner on public.semar_v21_assets(owner_id,project_id,created_at desc);
create index semar_v21_job_owner on public.semar_v21_jobs(owner_id,project_id,created_at desc);
create index semar_v21_queue_ready on public.semar_v21_jobs(created_at,id) where status='queued';
create index semar_v21_queue_lease on public.semar_v21_jobs(lease_until) where status='running';

alter table public.semar_v21_projects enable row level security;
alter table public.semar_v21_assets enable row level security;
alter table public.semar_v21_jobs enable row level security;
-- Server-only API. No client access to execution jobs, storage object paths, or direct mutations.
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
 update public.semar_v21_jobs
 set status='reconciliation',stage='lease_expired',updated_at=now()
 where status='running' and lease_until<extract(epoch from clock_timestamp());
 select j.id into next_id
 from public.semar_v21_jobs j where j.status='queued'
 order by j.created_at,j.id limit 1 for update skip locked;
 if next_id is null then return; end if;
 return query update public.semar_v21_jobs j
 set status='running',stage='claimed',lease_token=gen_random_uuid(),
 lease_until=extract(epoch from clock_timestamp())+p_lease_seconds,updated_at=now()
 where j.id=next_id and j.status='queued' returning j.*;
end;
$$;
revoke execute on function public.semar_v21_claim(integer) from public,anon,authenticated;
grant execute on function public.semar_v21_claim(integer) to service_role;

insert into storage.buckets(id,name,public,file_size_limit,allowed_mime_types)
values('semar-engine-media-v21','semar-engine-media-v21',false,104857600,
array['image/png','image/jpeg','image/webp','video/mp4','audio/wav','audio/x-wav','audio/mpeg','audio/mp4','audio/x-m4a'])
on conflict(id) do nothing;
do $$ begin
 if exists(select 1 from storage.buckets where id='semar-engine-media-v21' and public) then
  raise exception 'Existing SEMAR engine bucket is public. Review the project before migration.';
 end if;
end $$;
-- Existing broad storage policies on a shared project must be audited before using this bucket.
-- No public storage policy added here; server service-role only. Do not expose service key.
commit;

-- Draft only. Generate a migration with Supabase CLI before applying.
create table public.projects (
 id uuid primary key default gen_random_uuid(),
 owner_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
 title text not null check (char_length(trim(title)) between 1 and 200),
 created_at timestamptz not null default now()
);
alter table public.projects enable row level security;
revoke all on public.projects from anon, authenticated;
grant select, insert, update, delete on public.projects to authenticated;
create policy project_owner on public.projects for all to authenticated
using ((select auth.uid()) = owner_id)
with check ((select auth.uid()) = owner_id);
create table public.scenes (
 id uuid primary key default gen_random_uuid(),
 project_id uuid not null references public.projects(id) on delete cascade,
 position integer not null check (position > 0),
 description text not null default '',
 unique(project_id,position)
);
alter table public.scenes enable row level security;
revoke all on public.scenes from anon, authenticated;
grant select, insert, update, delete on public.scenes to authenticated;
create policy scene_owner on public.scenes for all to authenticated
using (exists(select 1 from public.projects p where p.id = project_id and p.owner_id = (select auth.uid())))
with check (exists(select 1 from public.projects p where p.id = project_id and p.owner_id = (select auth.uid())));

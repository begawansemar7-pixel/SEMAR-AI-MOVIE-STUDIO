-- Follow-up performance advisor remediation for the isolated schema only.
begin;
set local lock_timeout = '3s';
set local statement_timeout = '15s';
create index semar_v21_approved_job_scope_idx
 on semar_movie_v21.projects(owner_id,id,approved_job_id);
commit;

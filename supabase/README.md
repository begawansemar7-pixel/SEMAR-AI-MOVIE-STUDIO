# Local Supabase development

Use Docker and the official Supabase CLI. No cloud project is needed.
Install CLI following https://supabase.com/docs/guides/local-development.
From repository root, inspect CLI help and initialize:
```sh
supabase --version
supabase init
supabase start
supabase migration new initial_schema
```
Copy drafts/initial_schema.sql into the newly generated migration file. Run supabase db reset only against the disposable local database (destructive to local data). Never link or push to a cloud project during this phase.
Use supabase status to obtain local endpoints and keys; do not commit them or expose forwarded database ports publicly.
Draft implements individual ownership, not collaborative workspace membership. Verify two distinct authenticated users cannot read or modify each other's projects or scenes, and anonymous access is denied. Test before deployment.

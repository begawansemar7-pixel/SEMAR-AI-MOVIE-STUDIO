# SEMAR AI Movie Studio 2.1 — Engine implementation
## Execution model
```mermaid
flowchart LR
    UI[Studio web console] --> API[FastAPI authenticated API]
    API --> DB[(Supabase Postgres / local SQLite)]
    API --> AS[(Private Storage / local filesystem)]
    DB --> W[Dedicated worker]
    W --> PL[Director / Screenwriter / Storyboard]
    PL --> HUB[Configured Model Hub 2.0]
    PL --> QA[Structured continuity checks]
    QA --> DB
    UI --> H[Human approval with SHA-256 + revision]
    H --> API
    W --> FF[FFmpeg assembly and decode QA]
    AS --> FF
    FF --> AS
    AS --> API
    API --> UI
```

### Current implementation boundary
The 2.1 engine runs a bounded, sequential production flow. Local mode uses deterministic templates, not an LLM. External mode uses three structured completions; the continuity role validates identifiers and exact duration mechanically, not appearance or artistic quality. Only the exact approved plan can create a render. Operators assign authorized assets to shots; current renderer is a composition engine, not a text-to-video generator. The MUSE corpus is retained as reference, not an unrestricted tool-executing crew.

## Supabase setup — isolated staging/local first
The dedicated development schema remains available. An approved shared staging project has also been migrated with a separate namespace; see the shared-staging section below. Install the current Supabase CLI and Docker following official documentation (https://supabase.com/docs/guides/local-development). Never reset an existing shared or production database.

1. Run `supabase init` from a **new, dedicated working copy** if no config exists. Run `supabase start` to create a local disposable Supabase stack.
2. Create a migration with `supabase migration new semar_engine_v21`. Copy the contents of `supabase/schema/engine_v21.sql` into the generated migration file. Review schema, grants, existing auth/storage policies, and resource limits.
3. Apply with `supabase db reset` only on the disposable local development stack. Inspect migration output, tables, private bucket and the claim RPC. On an explicitly approved remote staging target, review migration diff, restrict access, and apply the reviewed migration through the normal team change process; no automatic production reset.
4. Set server-side configuration using the approved project URL, publishable (or legacy anon) key, and **legacy service_role JWT**. Do not paste service keys in chat, web UI, or repository. Load secrets from local setup/deployment secret store. The current adapter uses legacy JWT-compatible service-role authentication; newer secret-key-only projects may need an adapter update.
5. `SEMAR_MODE=supabase`, `SUPABASE_URL` (HTTPS staging origin or loopback HTTP for local CLI), `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_STORAGE_BUCKET=semar-engine-media-v21`. Both API and worker require identical settings. For local CLI, run the Python processes directly on the host so loopback resolves to local Supabase.
6. Create two test Auth users, obtain a short-lived access token via the supported Supabase Auth client/login flow, open the engine, and use the user access token in the console. It is held in memory, not localStorage. Use the service key only on server. The console does not yet implement login/refresh.
7. Run smoke cases: user A creates/approves/renders; user B cannot list, read or download A's projects/media/results; unprivileged direct Data API/storage requests are denied; verify actual bucket size limit and upload/storage deletion behavior; ensure same job is not claimed twice; simulate invalidated approval and expired lease. The Python adapter tests use network-free mocks. The shared staging SQL smoke test additionally verifies real PostgreSQL permissions and state transitions; it does not verify external Auth/REST/Storage HTTP. A shared project with broad Storage policies requires independent audit; a dedicated project is preferred for credential isolation.

### Data model
- `semar_v21_projects`: owner, brief, target duration/aspect/language, monotonic approval revision, approved plan ID and digest.
- `semar_v21_assets`: owner/project scope, rights attestation, media type/metadata, immutable key and SHA-256.
- `semar_v21_jobs`: project/owner scope, idempotency request key, typed specification, status/stage, result, lease token/expiry and timestamps.
- `semar_v21_claim`: service-only invoker function; `FOR UPDATE SKIP LOCKED`, transitions expired work to reconciliation rather than duplicate paid work.
- Private Storage bucket: auto-generated UUID path per owner/project, no client policies defined, server gateway only.

RLS and explicit grants block direct anonymous/authenticated access. Service-role execution bypasses RLS, so the API includes owner filters on each user-facing query; protecting the server key is mandatory. The original dedicated-project schema source is not the shared-staging migration. File and row creation are not a distributed transaction; failed/uncertain writes require reconciliation and orphan cleanup.

### Shared staging: isolated physical schema and API compatibility

Use only on an explicitly approved shared staging project. The migration creates the physical schema `semar_movie_v21` and three tables (`projects`, `assets`, `jobs`), then provides service-role-only, auto-updatable `security_invoker` views named `public.semar_v21_projects`, `public.semar_v21_assets`, and `public.semar_v21_jobs`. The existing backend's REST paths are unchanged. The public claim RPC is security invoker with an empty search path. Do not expose the private schema by changing the global Data API settings.

For the approved staging rollout, these two migrations were applied successfully on 2 Jan 2027 (Asia/Jakarta):
- `supabase/schema/engine_v21_shared_staging.sql`: isolated schema, compatibility views, queue RPC, private bucket.
- `supabase/schema/engine_v21_shared_staging_fk_index.sql`: covering index for approval foreign key.

These files document the exact additive SQL. They are **alternatives** to the dedicated-project schema source, not cumulative with it. Use only one variant on a given project; don't reapply an already-recorded migration. Do not publish project-specific references or service-role keys in repositories.

Preflight and postflight verified unchanged structure/constraints/indexes/grants/RLS-policy fingerprint for existing Labs tables, no existing storage buckets or storage policies, and no custom Auth user triggers. The migration adds only the new schema, three views, one RPC and a private 50 MiB bucket; it does not modify global Data API settings or existing storage policies. The staging renderer now enforces the shared 50 MiB bucket cap before upload; local rendering retains its 100 MiB cap. Project-level limits may be lower. Direct client access is denied by grants, RLS and absence of Storage policies. Re-audit if broader Storage policies are added in the shared project.

`scripts/verify-engine-staging.sql` is a real PostgreSQL smoke test for a newly empty Movie Studio staging schema, with intentionally rolled-back test users, projects, assets and jobs. It verifies inserts through the service-role views, owner query filters and foreign keys, request idempotency, queue claim, revision controls, lease recovery and denied client access. It refuses to run against an already populated Movie Studio queue or custom Auth triggers. No synthetic data remains after the test.

Logical schema separation is **not** credential isolation. A project-wide service-role key is privileged over both applications. Keep it only in a protected, isolated server/worker environment; use a dedicated Supabase project for production where possible. Actual live HTTP Auth/Data API/Storage upload/download and an external Model Hub call still need an authorized secure runtime with credentials and network access. The existing Labs app was not redeployed.

## SEMAR Model Hub 2.0 integration
The adapter accepts an operator-configured OpenAI-compatible endpoint, not a verified proprietary Model Hub endpoint. Check actual gateway URL, supported model alias, JSON response schema, model licensing, data retention and pricing before enabling. It calls `POST {MODEL_HUB_BASE_URL}/chat/completions` (base ends `/v1`).
- `MODEL_HUB_ENABLE_EXTERNAL=1`
- `MODEL_HUB_BASE_URL=https://<approved-gateway>/v1`
- `MODEL_HUB_API_KEY` in server secret store
- `MODEL_HUB_MODEL` approved model alias
- `MODEL_HUB_MAX_RUN_COST_USD` operator-reviewed estimate for three calls; **not** a billing guarantee or enforced provider quota
- `MODEL_HUB_MAX_OUTPUT_TOKENS` 100–4096 per call (default 1800)

Explicit per-run consent must cover the configured estimated cost and send the creative brief/previous stage output to the gateway. Each stage uses a strict Pydantic schema; invalid outputs stop the job. Three calls maximum per run, no automatic retry after uncertain provider effects. Provider-reported token usage is recorded if supplied. Enterprise FinOps, provider quotas and routing policies belong in the gateway; do not infer real cost from the ceiling. The actual provider contract was tested with mock HTTP responses only; no live provider credential or spend used.

## API & queue
API OpenAPI: `/api/docs`. Base prefix `/api/v1`. All routes except health require a Bearer user session.
| Method | Route | Purpose |
|---|---|---|
| GET | /health, /session | API configuration status / authenticated session |
| GET / POST | /projects | List / create |
| GET | /projects/{id} | Project details |
| POST | /projects/{id}/plans | Queue planning with UUID request key and consent |
| POST | /projects/{id}/approval | Successful plan ID, SHA-256, exact revision |
| GET / POST | /projects/{id}/assets | List / upload raw media (Content-Type, X-Rights-Confirmed=true) |
| POST | /projects/{id}/demo-assets | Import original illustrative media |
| POST | /projects/{id}/renders | Queue exact approved shot-to-asset mapping |
| GET | /projects/{id}/jobs, /jobs/{id} | Worker status and output |
| POST | /jobs/{id}/cancel | Cancel queued job only |
| GET | /jobs/{id}/download | Verified MP4 from private storage with checksum check |

Jobs persist after restart. A separate worker polls and claims work. A 30-minute lease handles bounded processing; stale work goes to reconciliation. Review uncertain model charges, storage or partial effects before manually re-queuing. Completed old approved versions remain downloadable; no retroactive deletion. Approval is exact-plan, not a legal confirmation; the user separately attests rights to media. Lists return the most recent 100 rows; pagination is a future requirement.

## Actual rendering
- Visual: PNG/JPEG/WebP stills or MP4 video. Audio: WAV/MP3/M4A (supported codecs only). Input ≤25 MiB, media duration ≤180s, dimensions ≤4096.
- Normalizes each shot to 1280×720 or 720×1280, 24 fps, H.264; fits source with black padding, trims or extends a short video by frozen final frame. Source audio is discarded. Optional authorized audio is encoded AAC, trimmed or padded. No generated soundtrack/music; silent by default.
- Shot duration exact, total 1–90s. Input and output SHA-256, FFprobe metadata and entire video/audio decode validation. Output limit 100 MiB (actual hosted bucket/global allowance may be lower).
- Commands use fixed arguments, no shell, no external media URLs; file/pipe protocols only, bounded process timeout and private temporary directory.
- For public service, additionally isolate media parsing into non-root restricted containers with CPU/memory/disk/time quotas and no outbound network, patched FFmpeg, MIME validation/checks, rate limits, request quotas, paid job limits, logging, storage lifecycle, signed access strategy, live integration tests and penetration testing. Current Dockerfile uses non-root, explicit volume and no-new-privileges but is **not** a hardened multi-tenant render farm.

## Verified / unverified
Actual local tests: two-shot 12-second landscape 1280×720 H.264/24fps decoded MP4, four-second portrait 720×1280 input-video and silent authorized audio fixture, auth and exact approval gates, invalid uploads, idempotency, concurrent queue claims and expiration, mocked Supabase Auth owner separation and REST owner filter, mocked three-call Model Hub structure. The previous 82 upstream source checks passed. A separate-process live HTTP smoke test also passed (static console served, API, worker, actual render and checksum-verified download).
Real Supabase PostgreSQL schema and state transitions passed on approved shared staging. Live HTTP Auth/Data API/Storage, external LLM, hosted deployment, Docker and browser test require environment-specific validation. The supplied optional browser script needs a functioning Chromium binary; the development environment's Chromium wrapper lacked the executable. No production rollout claimed.

## Next phases
1. Approved isolated Supabase staging, live RLS/Storage/end-to-end gate, real Model Hub validation with cost limits.
2. Supabase Auth sign-in/refresh, operational dashboard, server-side role/quotas, durable audit events and scoped media access.
3. Image/video/speech provider adapters (generator jobs with explicit cost approvals, consent and safety policies); GPU render worker; Blender/ComfyUI integrations with audited tool contracts.
4. Script/shot-level approval, character and visual continuity scoring, timeline editing, revision history, collaboration, rights ledger and export presets.

# Isolated SEMAR Movie Studio 2.1 staging runtime

The PostgreSQL shared-staging migration and live SQL smoke checks are complete. The next deployment is a **new separate Movie Studio runtime**, not the existing Labs application. No new hosting service, provider account, secret or paid model call is created by this repository.

## Runtime choice

Use a network-enabled Docker host or managed container service with two independent services from this repository branch. A static website or request-only frontend/serverless deployment alone cannot run the continuous FFmpeg queue worker.

| Service | Container command | Network |
|---|---|---|
| API + studio web UI | Dockerfile default (Uvicorn, 8080) | HTTPS frontend/protected ingress to 8080; no service-role key in browser |
| FFmpeg worker | `python -m semar_engine.worker` | No public ingress; outbound approved Supabase origin |

Initial resource starting point (subject to host capacity and pricing): API 1 CPU/768 MiB; worker 2 CPUs/2 GiB; do not promise throughput. Use one worker initially. Review live hosting plan and cost before creating resources; no automatic upgrades or paid providers. Both services need the same code revision, approved Supabase origin, bucket, and server-side credentials.

For a managed Docker host: configure a separate API service with the Dockerfile and port 8080, and a separate background service with the worker command. Build from the reviewed feature branch, not `main`. Protect staging access with operator-approved auth/HTTPS; the app's project API also verifies Supabase user bearer tokens. Use `GET /api/v1/health` only for process liveness; actual queue/DB/Storage success is established through the networked smoke test.

## Self-hosted Docker Compose on an approved host

The dedicated `compose.staging.yaml` is independent of the local-development `compose.yaml`. It disables external LLM calls, binds the API to 127.0.0.1, runs non-root using the Dockerfile, removes Linux capabilities, uses read-only roots and bounded writable tmpfs, and limits CPU/memory/processes. It needs a compatible Docker Compose implementation, port availability, and sufficient host memory. This configuration has been statically parsed; Docker execution was unavailable in the development environment.

On the approved host clone/checkout the reviewed branch, copy `.env.example` to an ignored `.env.staging`, then fill credentials **on the host** from the authorized Supabase dashboard or secret manager (never put secret values in chat, source, build args, screenshots or logs). Restrict file mode to owner read/write. Managed hosts should use their secret settings instead of a file.

| Secret/config name | Where | Purpose |
|---|---|---|
| `SUPABASE_URL` | API + worker | Approved shared-staging HTTPS origin |
| `SUPABASE_PUBLISHABLE_KEY` | API + worker | Supabase Auth user verification (publishable or legacy anon) |
| `SUPABASE_SERVICE_ROLE_KEY` | API + worker only | Legacy service-role JWT for Data API and private Storage |
| `SUPABASE_STORAGE_BUCKET` | API + worker | `semar-engine-media-v21` |
| `SEMAR_MODE` | API + worker | `supabase` |
| `MODEL_HUB_ENABLE_EXTERNAL` | API + worker | `0` until gateway, model and cost approval |

The shared project service-role key is privileged across both applications; never expose it in the UI, smoke-test client, public repository or an unrelated runtime. Prefer dedicated project credential isolation for production. No Supabase schema is reset/applied by application startup. The staging render output limit is 50 MiB, aligned with the registered shared bucket cap (project-level storage limits may be lower).

```bash
chmod 600 .env.staging
docker compose -f compose.staging.yaml up --build -d
docker compose -f compose.staging.yaml ps
curl --fail http://127.0.0.1:8080/api/v1/health
```

The console is at `/engine.html`. Use a secured reverse proxy or approved private port forwarding if a remote review is needed. Do not publicly expose a development token or a raw shared-service credential. Stop only this Compose project if necessary, not the Labs deployment.

## Networked smoke test (no model spend)

Prepare two **dedicated, distinct, non-anonymous staging Auth users** through the approved Supabase Auth flow. Obtain their short-lived user access tokens; provide them via a private environment/secret manager on the operator's test machine, not in chat, terminal history, source, or runtime logs. The driver does not need a service-role key.

Set these test-machine environment variables securely:
- `SEMAR_STAGING_HTTP_TEST=1` explicitly approves creating synthetic fixtures in Movie Studio.
- `SEMAR_STAGING_API_URL` — actual approved HTTPS origin, or loopback API for a secured host.
- `SUPABASE_URL` — approved Supabase project origin (must be the same project as the engine).
- `SUPABASE_PUBLISHABLE_KEY` — publishable or legacy anon key, not a privileged key.
- `SEMAR_STAGING_TOKEN_A`, `SEMAR_STAGING_TOKEN_B` — real user access tokens.

Install the Python requirements and FFmpeg/ffprobe on the test machine; then run:

```bash
python scripts/verify-engine-staging-http.py
```

The test checks actual Supabase Auth subjects, engine session mode, two-user project isolation, idempotency, real private-media upload using original demo stills, rejected pre-approval render, exact/revision approval, real 12-second two-shot MP4, cross-owner download denial, checksum, independent FFmpeg probe/decode, and direct client REST/private/public Storage endpoint denial. The external LLM is disabled by design for this first test.

The script prints a unique test project ID immediately after creating it. It retains only the newly created synthetic film, asset and job data for review, including on failure. No shared data is deleted and no automatic retry of uncertain jobs occurs. Remove test fixtures later through a separately authorized, exact-scope cleanup. Never run the SQL rollback smoke test against a populated Movie Studio queue.

Local verification exercised the networked driver against the actual local FastAPI + worker + FFmpeg with mocked Supabase HTTP transport and a local database/storage. It proves driver control flow and independent decode, **not** live external Auth, REST or Storage. Actual deployment and networked run remain pending secure runtime and test credentials.

## Model Hub live test (separate approval)

After the deterministic test succeeds, obtain the approved gateway HTTPS origin ending in `/v1`, model alias, provider data/licensing policy, and operator-verified cost ceiling. Configure `MODEL_HUB_API_KEY` in the API/worker secret manager, not the client. Only then explicitly change `MODEL_HUB_ENABLE_EXTERNAL` to `1` in both services with the estimated ceiling and output-token bound; the supplied staging Compose forces it to `0` as the safe default (make a reviewed override for intentional enablement). Run one original synthetic planning test through the human consent gate. Do not retry uncertain paid calls automatically. The estimated ceiling is not an enforced provider bill limit.

External model video/voice generation is not yet implemented; the engine produces actual MP4 assembly from authorized media.

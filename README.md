# SEMAR AI MOVIE STUDIO 2.1
**Autonomous Film Production Engine** — from story idea to a verified MP4.

## Getting started
The repository contains the existing 2.0 MUSE planning workspace and a new integrated 2.1 FastAPI engine. The 2.1 workflow is executable locally with SQLite, filesystem object storage, deterministic planning, human approval, and an actual separate FFmpeg worker. Supabase Auth/Data API/private Storage and an OpenAI-compatible Model Hub 2.0 connector are implemented. The approved shared-staging PostgreSQL migration and SQL smoke test passed; live HTTP Auth/Storage and the external Model Hub require secure runtime configuration and testing. See the isolated shared-staging variant in the engine guide.

Requirements: Python 3.12+, FFmpeg/ffprobe with libx264, modern browser. Node.js is required only for source verification.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r apps/engine/requirements.txt
export PYTHONPATH="$PWD/apps/engine"
export SEMAR_MODE=local
export SEMAR_DEV_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
# Keep the token in your own terminal; use it only in the local engine sign-in input.
echo "$SEMAR_DEV_TOKEN"
python -m semar_engine.worker &
python -m semar_engine.api
```

Open **http://127.0.0.1:8080/engine.html**. Paste your local development token, create a project, queue a deterministic plan, wait for the worker, approve, add original demo images, assign shot media, render, and play/download the MP4. The original MUSE workspace remains at **/**. Its local-only projects do not automatically migrate into the 2.1 database.

For Docker, copy `.env.example` to `.env`, put a generated random secret in `SEMAR_DEV_TOKEN`, and run `docker compose up --build`. Docker files are supplied but Docker was not present in the test environment. Stop services with Ctrl+C / compose down. Local mode is single-user development only.

## Verify
```bash
bash scripts/verify-engine.sh
```
The test suite checks authentication, ownership, idempotency, worker leases, exact approval, model adapter request contracts (mocked), and actual 16:9 and 9:16 renders. It writes a verified 12-second two-shot MP4 to the ignored `.test-results` directory. Run `python scripts/verify-engine-http.py` to verify the live HTTP API with its separate worker and an actual download. Optional browser end-to-end test: install Playwright/Chromium locally and run `python scripts/verify-engine-browser.py`.

## What is new
- Server-managed projects, asset metadata, approvals and durable asynchronous jobs.
- Supabase Auth bearer access token verification, server-only Data API, RLS-denied direct client access, private Storage and atomic claim RPC.
- Director → Screenwriter → Storyboard Artist → continuity validation orchestrator. The external LLM path is enabled only by operator configuration and explicit estimated-cost consent, with no automatic paid retries.
- Actual FFmpeg shot assembly from authorized media; 720p H.264, 24 fps, portrait or landscape, optional authorized audio, SHA-256 and full decode verification.
- Live production console, approved shot-to-asset mapping and verified MP4 download.

## MUSE integration
The 2.0 workspace preserves 32 upstream skill documents, 16 visual research profiles, 8 crew-role documents, and 131 structured cinematography entries. The 82 imported documents/data files preserve their original Git blob SHAs and MIT notices. See [third-party notices](apps/studio-web/upstream/README.md). The 2.1 runtime uses the production stages as a design reference, not an executable wrapper for every upstream skill. No external MUSE tools are auto-executed.

## Scope and deployment
Read [STAGING_RUNTIME.md](docs/STAGING_RUNTIME.md) for isolated staging runtime, secure credentials and the networked HTTP smoke test. Read [ENGINE_2.1.md](docs/ENGINE_2.1.md) for installation, Supabase migration, Model Hub 2.0, API, actual rendering, and known limitations. [PRD.md](PRD.md) describes the earlier product direction. No actual live generative image/video provider calls, complete virtual crew execution, enterprise collaboration, render farm, or production deployment yet.

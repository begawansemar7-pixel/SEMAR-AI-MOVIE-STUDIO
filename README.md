# SEMAR AI MOVIE STUDIO

From Story Idea to Cinematic Production.

An AI-native filmmaking workspace for screenplay, storyboard, character continuity, media generation, audio, editing and rendering.

## Status
The cinematic browser-based planning MVP is available in [apps/studio-web](apps/studio-web/). It is a functional, local-first prototype with MUSE reference integration. No production backend, paid provider connection, full upstream runtime, or render worker is active in this repository.

## Run the current MVP

Requires Python 3 and a modern browser. Serve the static assets rather than opening the HTML directly, so the original skill documents can load via HTTP:

```bash
python3 -m http.server 8080 --directory apps/studio-web
```

Open http://localhost:8080. Browser-local data is isolated by origin. Use the export functions to back up project plans.

Verify source integrity and syntax using Node.js:

```bash
node scripts/verify-studio.mjs
```

## MUSE integration

The site contains 32 upstream skill documents, 16 visual research profiles, 8 crew-role documents, and 131 structured cinematography entries. The 82 imported documents/data files are preserved with their original Git blob SHAs and MIT license notices. See [third-party notices](apps/studio-web/upstream/README.md) and the source links in the skill library.

Implemented: production projects, script and story bible, storyboard, shot manager, local image references, 12 crew-role assignment templates, sequential human approval, character/style locks, four-seat human review, silent animatic, model-neutral scene prompts, craft references and JSON handoff.

Not implemented: actual AI media generation, agent-runtime execution, provider-specific compiler validation, multi-tenant cloud persistence, API credentials, collaborative editing, render farm or finished MP4 output. No external model calls are made.

## Proposed stack
Next.js, FastAPI, Supabase, Model Hub 2.0, ComfyUI, Blender MCP and FFmpeg.

## Security
Never commit API keys, credentials, private assets or personal data. Review third-party code and model licenses before adoption. Do not run imported instructions or external scripts without review; use original or authorized assets and rights-cleared audio.

See [PRD.md](PRD.md) for the proposed product and backend roadmap.

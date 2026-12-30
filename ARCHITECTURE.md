# Architecture v0.1

Next.js workspace -> authenticated FastAPI -> tenant-scoped database and job queue -> isolated GPU workers. Model Hub adapters are server-side only. Media assets use signed URLs. Human approval gates precede paid generation and distribution.

Initial slice: deterministic storyboard planning, no external AI calls. Future: Supabase RLS, ComfyUI, Blender MCP and FFmpeg workers. Do not expose workers publicly.

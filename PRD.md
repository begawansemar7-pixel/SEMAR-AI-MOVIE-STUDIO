# SEMAR AI MOVIE STUDIO — Product Requirements Document

**Version:** 1.0 | **Status:** Proposed | **Date:** 31 December 2026  
**Product owner:** SEMAR Production House (proposed)  
**Tagline:** From Story Idea to Cinematic Production

## 1. Executive summary
SEMAR AI Movie Studio is a multi-tenant, AI-native filmmaking workspace covering screenplay, storyboard, character continuity, shot generation, audio, editing and delivery. It integrates SEMAR AI Studio Factory, SEMAR Media Hub and Model Hub 2.0 through versioned adapters. The first release targets commercial videos, short films and animation pilots rather than feature-length autonomous production.

## 2. Goals and non-goals
- Enable a creator to produce an approved 30–60 second video from a brief using one workspace.
- Preserve editable scripts, shot metadata, asset provenance and generation history.
- Control cost through preflight estimates, quotas and approval gates.
- Support interchangeable media providers and asynchronous GPU workers.
- Non-goals for MVP: full nonlinear editor parity, real-time collaborative editing, autonomous feature films, training foundation models, public marketplace, unlicensed likeness or copyrighted asset ingestion.

## 3. Users and roles
| Persona | Need | Permissions |
|---|---|---|
| Creator | Rapid short-form production | Own projects, generate within quota |
| Director | Creative continuity and shot approval | Edit and approve assigned projects |
| Editor | Assemble and export sequences | Edit timeline, export approved assets |
| Producer | Budget and delivery oversight | Approve spend, manage team |
| Tenant admin | Security and billing | Manage membership, quotas and settings |
| Platform operator | Reliability | Operational metadata; audited break-glass access only |

## 4. Product scope and requirements
Priority P0 = MVP, P1 = production automation, P2 = commercialization/scale. All P0 requirements are release gates.

| ID | Module | Priority | Requirement and acceptance criteria |
|---|---|---|---|
| FR-01 | Workspace | P0 | Create, rename and archive projects; unauthorized tenant requests return 403/404; project state persists after reload. |
| FR-02 | Director | P0 | Convert brief into structured creative treatment with genre, audience, duration, aspect ratio and constraints; user approves before downstream generation. |
| FR-03 | Script | P0 | Generate and edit screenplay with scene IDs, dialogue and estimated duration; retain immutable revisions and export Markdown/JSON. |
| FR-04 | Storyboard | P0 | Create ordered shot cards with camera, framing, duration, prompt and reference assets; reorder and approve individual shots. |
| FR-05 | Character | P0 | Store character bible, reference images and consent status; each shot records reference version and seed where supported. No guarantee of perfect continuity. |
| FR-06 | Cinematic | P0 | Generate image and video per shot via adapter; show estimate, job state, preview, retry and alternate takes; provider failure never silently marks a shot complete. |
| FR-07 | Animation | P1 | Submit allowlisted Blender worker tasks; return preview and GLB/FBX or video where supported; no arbitrary remote Python execution. |
| FR-08 | Voice | P0 | Generate narration using licensed preset voices; allow timing adjustments and WAV export. Custom voice cloning P1 requires verified consent. |
| FR-09 | Music | P1 | Attach licensed soundtrack/SFX or generate through approved provider; record usage rights and attribution. MVP accepts authorized uploads. |
| FR-10 | Editing | P0 | Arrange approved clips and narration, trim, add captions and basic transitions; preview timeline and export MP4. |
| FR-11 | Media library | P0 | Upload, tag, preview and version assets; signed URLs, MIME/size validation, quarantine and rights metadata. |
| FR-12 | Render farm | P0 | Queue render jobs with progress, cancel, timeout, retry and output checksum; retries cannot create duplicate charges internally. |
| FR-13 | Distribution | P0/P2 | P0 downloadable MP4 and provenance manifest; P2 authorized publishing connectors and approval workflow. |
| FR-14 | FinOps | P0 | Display estimated and actual usage by project/provider; reserve budget atomically before submission; enforce hard tenant cap. |
| FR-15 | Collaboration | P1 | Invite project members, comments, review decisions and audit history. |
| FR-16 | Billing | P2 | Subscription and credit ledger, payment webhooks with signature verification and idempotency; test mode before live payments. |
| FR-17 | Quality | P0 | Flag missing assets, duration mismatch, rights gaps and failed jobs before final export; human approval required. |
| FR-18 | Administration | P0 | Manage provider availability, quotas and job failures without exposing credentials or cross-tenant assets. |

## 5. User journey
1. Sign in, select workspace and create project (commercial, short movie or animation).
2. Enter brief, target audience, duration, style, language, aspect ratio and maximum spend.
3. Director agent proposes treatment; user approves or edits.
4. Screenwriter produces versioned script; storyboard agent produces shot list.
5. User defines characters and authorized reference assets, approves storyboard.
6. Generate keyframes and clips; inspect takes, regenerate only selected shots.
7. Generate narration, add authorized music and captions; arrange timeline.
8. Run continuity, rights and technical checks; producer approves final render.
9. Download MP4, captions and production manifest; review actual cost.

## 6. UX and design system
Dark cinematic workspace with accessible contrast, keyboard navigation, visible focus, reduced-motion support and responsive project management. Desktop-first editing; mobile supports review, approval and job monitoring.

Navigation: Dashboard / Projects / Script / Storyboard / Characters / Generate / Audio / Timeline / Assets / Render Queue / Settings. Main editor uses left scene navigation, central preview and right properties inspector; bottom timeline. Every generation action shows cost estimate, provider, status and cancel option where supported. Empty, loading, failure and permission-denied states are mandatory. Never represent mock output as generated media.

## 7. Architecture
```mermaid
flowchart TD
 U[Next.js workspace] --> A[FastAPI production API]
 A --> D[Supabase Auth and PostgreSQL]
 A --> S[Private object storage / SEMAR Media Hub]
 A --> Q[Durable job queue]
 Q --> O[LangGraph orchestration workers]
 O --> M[Model Hub 2.0 / LiteLLM for supported LLM calls]
 O --> P[Media provider adapters]
 P --> C[ComfyUI GPU worker / commercial APIs]
 P --> B[Isolated Blender worker]
 P --> F[FFmpeg render worker]
 C --> S
 B --> S
 F --> S
 O --> D
```
Frontend: Next.js/TypeScript, React, Tailwind, optional Three.js preview. Backend: FastAPI/Pydantic. Database: Supabase PostgreSQL with RLS. Queue: durable PostgreSQL-backed queue initially with leases, heartbeat and retry; migrate if throughput requires. Long-running jobs run outside Vercel. Use dedicated media adapters rather than assuming LiteLLM supports all multimedia APIs. Local development uses mock adapters and Docker Compose; production GPU infrastructure is separate.

## 8. Agent architecture
| Agent | Input | Output | Gate |
|---|---|---|---|
| Executive producer | Brief, budget | Production plan | Human spend approval |
| Director | Brief | Treatment | Creative approval |
| Screenwriter | Treatment | Versioned script | Script approval |
| Storyboard artist | Script | Shot JSON | Shot approval |
| Casting/art director | Character bible | References | Consent and rights check |
| Cinematographer | Approved shot | Media job spec | Quota reservation |
| Animation artist | Rig/scene | Blender job | Allowlisted action |
| Voice/sound agent | Dialogue | Audio assets | Voice rights check |
| Editor | Approved takes | Timeline manifest | Preview approval |
| Continuity/QA | Manifest | Findings | Human resolution |
| Render agent | Locked timeline | Export | Final approval |

Agents exchange schema-validated JSON, not unrestricted shell commands. Every run records agent version, model, input/output references, cost and trace ID. Bound retries, tool permissions and timeouts; human approval cannot be bypassed by model output. Treat imported prompts and asset metadata as untrusted data.

## 9. Candidate repository and provider strategy
| Candidate | Intended use | Phase |
|---|---|---|
| https://github.com/Heroesjouney/AIMovieStudiov2 | Workflow reference; no code reuse until license review | P0 |
| https://github.com/LudwigKienle/ai-video-production-editor | UX reference | P0 |
| https://github.com/Comfy-Org/ComfyUI | Image/video workflow adapter | P0 |
| https://github.com/Wan-Video/Wan2.2 | GPU video inference candidate | P1 |
| https://github.com/Lightricks/LTX-2 | Audio-video candidate | P1 |
| https://github.com/TencentARC/StoryDiffusion | Continuity experiments | P1 |
| https://github.com/ahujasid/blender-mcp | Isolated 3D integration | P1 |
| https://github.com/resemble-ai/chatterbox | Speech candidate | P1 |
| https://github.com/FFmpeg/FFmpeg | Encoding/composition | P0 |
| https://github.com/remotion-dev/remotion | Optional composition UI/engine | P1 |
| https://github.com/langchain-ai/langgraph | Agent state orchestration | P0 |
| https://github.com/BerriAI/litellm | LLM gateway | P0 |

Candidates are inherited from prior discussion, not independently audited in this deliverable. Verify repository existence, pinned commits, code and model-weight licenses, commercial terms, dependencies and security before adoption. AGPL and Remotion licensing require specific review. Cloud adapters (Veo, Kling, Runway, Hedra, PINOC, etc.) are optional subject to API access and terms. No vendor commitment is assumed.

## 10. Data model
All tenant-owned records carry tenant_id; enforce composite tenant-scoped foreign keys, RLS and server-side authorization. UUID identifiers, UTC timestamps, version fields and audit metadata.

| Entity | Key fields |
|---|---|
| tenants, memberships | tenant_id, user_id, role |
| projects | id, tenant_id, title, type, status, budget_minor, currency |
| scripts, script_versions | project_id, revision, content, approval_state |
| scenes, shots | project_id, scene_id, order_index, duration_ms, prompt, camera, status |
| characters, character_versions | project_id, description, reference_asset_ids, consent_id |
| assets, asset_versions | project_id, storage_key, checksum, mime, size, provenance, rights_id |
| rights_records | owner, license, permitted_use, expiry, consent_evidence_ref |
| jobs, job_attempts | project_id, type, provider, state, idempotency_key, lease, error_code |
| agent_runs | job_id, agent_version, model, trace_id, usage |
| timelines, timeline_versions | project_id, tracks_json, fps, duration_ms |
| approvals | entity_type, entity_id, revision, actor_id, decision |
| usage_ledger | job_id, event_type, amount_minor, currency, provider_usage |
| exports | timeline_version_id, asset_id, manifest_id |
| audit_events | actor_id, action, target_id, timestamp, trace_id |

Job lifecycle: queued → running → succeeded/failed/canceled; running → retry_wait → queued; unknown provider outcomes enter reconciliation before retry. Approval is separate from job success. Archive/delete policies must account for legal retention and consent withdrawal.

## 11. API requirements
REST `/v1`, bearer JWT, JSON schema validation, pagination and consistent error envelope `{code,message,trace_id}`. Tenant identity derived from authenticated membership, never trusted from request body. Mutating generation endpoints require Idempotency-Key.

| Method | Endpoint | Purpose |
|---|---|---|
| POST/GET | /projects | Create/list projects |
| GET/PATCH | /projects/{id} | Read/update project |
| POST | /projects/{id}/scripts | Generate script job |
| POST | /projects/{id}/storyboards | Generate storyboard job |
| POST | /projects/{id}/characters | Create character |
| POST | /projects/{id}/assets/upload-url | Authorized upload |
| POST | /shots/{id}/generate | Generate shot take |
| POST | /projects/{id}/audio | Generate narration |
| GET | /jobs/{id} | Job status |
| POST | /jobs/{id}/cancel | Request cancellation |
| POST | /jobs/{id}/retry | Retry eligible failure |
| PUT | /projects/{id}/timeline | Save versioned timeline |
| POST | /approvals | Approve exact revision |
| POST | /projects/{id}/exports | Queue final render |
| GET | /projects/{id}/usage | Budget and actual usage |
| POST | /webhooks/{provider} | Signed provider callback |

Generation returns HTTP 202 and job ID. Use polling initially; SSE optional. Verify webhook signatures, replay window and event IDs. Never return raw provider secrets or internal stack traces.

## 12. Security, privacy and rights
- Supabase Auth, RBAC, RLS, private buckets and short-lived signed URLs. Service-role keys only on trusted backend.
- Encrypt transport and secrets; rotate credentials; redact prompts containing personal data from logs.
- Validate uploads, restrict egress and remote URLs, prevent SSRF/path traversal, sandbox media decoders and Blender workers with CPU/memory/time limits.
- No arbitrary model-generated Python, shell or ComfyUI custom-node installation in production. Pin dependencies and scan SBOM, containers and secrets.
- Require rights records for external assets, consent for voice/likeness cloning, and moderation for harmful or deceptive content. Block export if required rights are missing; record AI-generated provenance.
- Implement privacy notice, data minimization, deletion/export requests and incident response consistent with Indonesia UU PDP; confirm cross-border processing and provider contracts with counsel.
- Audit privileged actions and budget changes; maintain backups and test recovery. No production secrets in repository or client bundle.

## 13. Nonfunctional requirements and KPIs
Proposed targets, not measured results. Validate with pilot baseline.
| Metric | Target |
|---|---|
| API p95 (excluding inference/upload) | <500 ms under 20 concurrent pilot users |
| Availability | 99.5% monthly control plane after pilot |
| Successful eligible generation jobs | >=90% excluding user cancellation |
| Pilot output | 30–60 second 1080p MP4, H.264/AAC |
| Time to first approved storyboard | <=15 minutes median |
| Production cycle | >=30% faster than measured manual baseline |
| Cost control | Zero accepted jobs exceeding configured hard cap |
| Tenant isolation | Zero cross-tenant access in security tests |
| Recovery | RPO <=24h, RTO <=8h, validated restore |
| Accessibility | WCAG 2.2 AA target for core workflow |

Inference latency and output quality vary by provider; show estimates rather than guarantee real-time generation. Observe queue age, failure rates, cost, GPU utilization and trace IDs. Alert on stuck jobs and quota anomalies.

## 14. Business model and AI FinOps
Indicative pricing in IDR, subject to unit economics and market validation; no sales assumed.
| Plan | Monthly price | Proposed positioning |
|---|---:|---|
| Creator | 299,000 | Individual workspace, limited credits |
| Professional | 999,000 | Higher quotas and commercial workflow |
| Studio | 4,900,000 | Team workspace and approvals |
| Enterprise | Custom | Dedicated controls and support |
| Commercial video service | From 5,000,000/project | Managed production |

Never promise unlimited GPU generation. Credit usage depends on provider, resolution, duration and retries. Cost per project = LLM + image + video + audio + render + storage/egress + allocated human labor. Contribution margin = (revenue − variable cost)/revenue. Target margin >=50% only after validation. Reserve estimated cost with contingency, reconcile actual provider bills and release unused reservations. Track currency conversion and taxes separately. Payment integration initially test mode only.

## 15. Testing and release gates
Use red-green-refactor for domain logic. Unit tests: budget reservations, state transitions, timeline validation, rights rules, adapter normalization. Integration tests: JWT/RLS, storage policies, queue leases, signed callbacks, provider mocks, retry/idempotency. E2E: brief → script → storyboard → generated takes → narration → timeline → approved export. Negative tests: cross-tenant IDs, concurrent overspend, malicious upload, missing rights, duplicate callback, worker crash, provider timeout, cancellation and recovery. Real-provider smoke test with explicit spend cap and authorized assets. Verify playable MP4 using ffprobe and manual playback. CI: lint, typecheck, unit/integration tests, dependency/secret scan and build. No production deployment until P0 acceptance criteria pass, critical/high exploitable findings resolved, license review completed and rollback tested.

## 16. Deployment topology
Proposed private repo `begawansemar7-pixel/SEMAR-AI-MOVIE-STUDIO`. GitHub Codespaces for development; Vercel preview for frontend; Supabase Singapore for staging subject to approval; separate container host for FastAPI/queue; cloud GPU for ComfyUI/video; isolated Blender and FFmpeg workers. MacBook Apple Silicon 8 GB: lightweight UI/API development and previews, not full video-model inference. Separate dev/staging/prod credentials and databases. No existing production resources may be modified without authorization. CI uses protected main, PR checks and manual production approval. Rollback via previous frontend/backend release and backward-compatible migrations.

## 17. 90-day delivery roadmap
| Period | Deliverables | Exit criteria |
|---|---|---|
| Days 1–10 | Repository, architecture, UX, license review, auth/RLS, CI | Tenant isolation tests pass |
| Days 11–20 | Project/script/storyboard/characters, mock adapters, asset storage | Approved storyboard persisted |
| Days 21–30 | Real media adapter, narration, timeline, queue, MP4 export, budget controls | One end-to-end pilot film and P0 gates pass |
| Days 31–45 | Continuity evaluation, second provider, Blender sandbox | Repeatable approved shots |
| Days 46–60 | Voice/lip sync, music, collaboration, QA automation | Three pilot productions evaluated |
| Days 61–75 | Credits, test-mode billing, monitoring, load/security testing | Unit economics and operational readiness reviewed |
| Days 76–90 | Commercial pilot, support playbook, scale decision | Go/no-go based on cost, quality and rights |

## 18. Risks and dependencies
| Risk | Mitigation | Owner (proposed) |
|---|---|---|
| Inconsistent characters | Versioned references, shot-level review, continuity benchmark | Creative lead |
| GPU cost overrun | Hard caps, estimates, reconciliation, short preview | Producer/FinOps |
| Provider lock-in | Adapter contract, portable assets and manifests | Engineering |
| License/IP violations | Code and weight license inventory, rights gates | Legal/product |
| Cross-tenant exposure | RLS, signed URLs, adversarial tests | Security |
| Unsafe agent execution | Allowlisted tools, sandbox, no arbitrary code | Engineering |
| Unavailable API/GPU | Mock mode, fallback provider, capacity checks | Operations |
| Low market demand | Paid pilot validation before scaling | Business lead |

## 19. Definition of done and open decisions
MVP done when a pilot user can complete FR-01–06, FR-08, FR-10–14, FR-17–18 at P0 scope, produce an approved playable video, see cost/provenance and pass release gates. Document actual limitations and support procedures.

Open decisions: initial video/image provider and credentials; GPU host and budget ceiling; Supabase project and Vercel team; storage retention; licensing/legal approval; pilot participants; commercial pricing; language coverage (proposed Indonesian and English). No repository, cloud resources, paid API calls or deployments have been created by this PRD. No code or provider integration has been tested. All architecture, pricing and KPI targets are proposed, not verified operational facts.
# SEMAR AI Movie Studio 2.0 — MUSE planning prototype

Buildless web application; no package installation or external API keys needed.

From repository root:

```bash
python3 -m http.server 8080 --directory apps/studio-web
node scripts/verify-studio.mjs
```

Open http://localhost:8080. The app uses browser localStorage; download JSON exports to retain a durable copy outside the browser.

## Source organization

- `index.html` and `style.css`: cinematic studio UI
- `app.js`: local projects, scripts, shots, assets, crew assignments and render specifications
- `muse.js`: auditable production planning, approval gates, character/style locks, manual review, silent animatic and prompt handoff
- `craft.js` and `craft-data.js`: 131 structured craft entries, technical references and visual research
- `muse-catalog.js`: source URL, file path, MIT pack and Git blob SHA for imported documents
- `upstream/`: read-only original source documents/data; separate original license per repository
- `assets/`: original non-personal demonstration concept images, encoded as WebP for portability

The samples do not represent real completed films. No production API, account data, backend credentials, private deployment metadata or private site configuration is included. Actual media generation and rendering require an authorized backend and reviewed upstream runtime.

## Dependencies and attribution

See [upstream/README.md](upstream/README.md). The external documentation is licensed under MIT; this does not automatically license third-party media, examples, models, model weights, or provider services. No such sample media or executables are included.

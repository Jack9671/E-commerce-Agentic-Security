# Project map and agent guidance

**Table of Contents**

- 1. Start here
- 2. Repository and task map
- 3. Working rules
- 4. Consolidate project memory
- 5. Keep tests in agent workspaces

## 1. Start here

Read this map before planning or changing the repository. Then explicitly read the relevant [backend map](backend/agent_workspace/AGENTS.md) or [frontend map](frontend/agent_workspace/AGENTS.md), including for work on their sibling source folders. Those nested instructions do not automatically apply outside their directories.

Open only the topic notes and source files relevant to the task. These documents are navigation memory for coding agents; current source and verified service state are the authority. They are separate from the application's runtime memory feature.

## 2. Repository and task map

Project A contains a protected refund agent, a LangHost backend with 32 traditional APIs plus compatibility and Optimaval management routes, and a React/Vite storefront with the Optimaval chat/memory/seller-document workspace and site-wide themes. The Render backend and Vercel storefront are deployed; public health and browser cross-origin connectivity have been verified. Local integration and bounded provider checks are recorded separately from live feature verification. The maps describe current source and recorded checks.

| Area | Responsibility | Read next |
| --- | --- | --- |
| [backend](backend/) | Independent agent/FastAPI packages and shared root LangHost startup; [package guide](backend/README.md) | [Backend map](backend/agent_workspace/AGENTS.md) |
| [frontend](frontend/) | React storefront, typed API client, Vercel configuration, and agent workspace | [Frontend map](frontend/agent_workspace/AGENTS.md) |
| [script](script/) | PostgreSQL schema/security and document ingestion | [Data and security](backend/agent_workspace/memory/data_and_security.md) |
| [.gitignore](.gitignore) | Secrets, environments, caches, generated artifacts | Read before adding new artifacts |

| Task | Smallest useful starting point |
| --- | --- |
| Agent behavior, model, middleware, context | [Agent architecture](backend/agent_workspace/memory/agent_architecture.md) |
| Refund request or approval | Backend map's refund skill rows, then [data and security](backend/agent_workspace/memory/data_and_security.md) |
| Database schema, identity, permissions | [Data and security](backend/agent_workspace/memory/data_and_security.md), then the named SQL files |
| Runtime memory or document ingestion | [Data and security](backend/agent_workspace/memory/data_and_security.md) |
| Frontend implementation | [Frontend map](frontend/agent_workspace/AGENTS.md) |
| Local setup or backend verification | [Development and validation](backend/agent_workspace/memory/development_and_validation.md) |
| Tests and reusable checks | [Backend testing](backend/agent_workspace/TESTING.md) or [frontend testing](frontend/agent_workspace/TESTING.md) |

Example: for a refund-policy change, read the backend map, its data/security note, the matching refund tool, and the business-policy middleware. Expand the search only when those sources reveal another dependency.

## 3. Working rules

- Recheck Git state, configuration, schema, dependency availability, and external service state before relying on them. Memory is not proof of current live behavior.
- Preserve unrelated edits and make the smallest correct change. Do not fix documented gaps unless the task includes them.
- Keep verified source facts, intended behavior, known limitations, and live verification distinct. Do not describe placeholders as implemented features.
- Use focused checks appropriate to the change. Report which checks actually ran and what remains unverified.

## 4. Consolidate project memory

After completing and verifying each task, review whether it produced durable project knowledge. If it did, update the smallest relevant map or topic note as part of that task; otherwise leave memory unchanged. This is an instruction-driven workflow, not a background service.

- Replace stale facts in place, merge duplicate explanations, and remove obsolete guidance. Do not append session diaries or repeated completion logs.
- Link claims to current source files; include a symbol name when it helps. Explain responsibility, constraints, and useful entry points instead of copying code.
- Repair links and routing tables after renames, moves, or feature additions. Update both workspace maps when a backend/frontend contract changes.
- Put shared rules here, backend detail in the backend workspace, and frontend detail in the frontend workspace. Add a focused note only when it reduces future reading; link it from its map.
- Record verification limits beside claims that need them. Remove a known limitation once its fix has been verified.
- Never store credentials, personal data, full logs, temporary task status, or production data in memory or fixtures.

Example: after changing refund eligibility, replace the old rule in the backend data/security note and retain its source link. Do not add a second competing description.

## 5. Keep tests in agent workspaces

All future agent-written testing code, including permanent regression tests, exploratory checks, fixtures, and reusable helpers, belongs under the appropriate `agent_workspace`. This applies to checks of `script` functionality too: use the backend workspace. Do not create new tests in `backend/tests`.

Use `tests/unit`, `tests/integration`, `tests/smoke`, `fixtures`, and `helpers` as described in the workspace testing guides. Create directories when they first contain useful files. Store disposable outputs under `artifacts`, which Git ignores. Keep reusable tests, helpers, and sanitized fixtures visible to Git.

Each workspace must maintain its testing guide as executable checks and tooling are introduced. Existing source documents, ingestion commands, and SQL initialization scripts remain in their production locations.

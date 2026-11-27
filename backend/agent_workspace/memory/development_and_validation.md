# Development and validation

**Table of Contents**

- 1. Source and environment entry points
- 2. Known configuration and path gaps
- 3. Choose focused verification

## 1. Source and environment entry points

Start with the [backend map](../AGENTS.md). Production Python lives under [backend/src/agent](../../src/agent/). Local imports use `agent`, with `backend/src` on Python's module search path. Do not reintroduce the old `graphs` namespace or `graph_*` entry exports.

Dependencies are listed in [requirements.txt](../../src/requirements.txt), including pinned Deep Agents and LangMem versions. Recheck installed versions for library-specific work. A local `backend/.venv/Scripts/python.exe` exists in the inspected checkout; verify availability in each environment. Do not infer its packages from a different Python interpreter.

[`pyproject.toml`](../../src/pyproject.toml) installs runtime dependencies from `requirements.txt`, packages the skill Markdown and schema snapshot, and defines the `dev` extra. [`langgraph.json`](../../src/langgraph.json) registers native compiled-graph factories and the custom FastAPI application. Follow [Agent Server and API](agent_server.md) for setup, environment variables, endpoints, and cloud readiness.

[Central settings](../../src/services/settings.py) load only optional `backend/src/.env` with `override=False`, before provider clients are constructed. Deployment variables take precedence. Do not print or copy credentials. Source-local legacy `LANGSMITH_AGENT_ID` settings must be removed when switching to Agent Server; use `LANGSMITH_PROJECT` for tracing.

## 2. Known configuration and path gaps

Backend schema inspection reads the packaged resource, which is checked against the canonical initialization SQL. Backend environment lookups use the shared settings loader. Runtime identity is established by the server auth hook, not supplied through public context.

The separate [shared ingestion](../../../script/rag_initialization/role/all/ingest.py) and [seller ingestion](../../../script/rag_initialization/role/seller/ingest.py) scripts retain their earlier `PROJECT_ROOT = parents[3]` configuration assumptions. They are not Agent Server startup commands and are outside this backend migration. Inspect their actual paths before running ingestion.

Native local server checks use deterministic provider adapters and a real disposable PostgreSQL database. Docker and cloud results are separate; do not equate package installation or local fake-provider execution with live DeepSeek/OpenAI/database access.

## 3. Choose focused verification

Follow the [testing guide](../TESTING.md). Put all saved check code here, including checks of SQL/ingestion scripts. The focused pytest suite is under this workspace, configured by `backend/src/pyproject.toml`. Default checks skip database mutations unless the loopback-only test helper supplies an explicit disposable database marker. See [TESTING.md](../TESTING.md) for actual commands; dependency-owned tests in `.venv` are not project tests.

| Change | Useful verification |
| --- | --- |
| Maps and memory | Resolve relative links; compare claims with relevant source; inspect task routes and Git ignore rules |
| Python rename/import | Parse affected source; resolve ordinary and string-based imports; use focused imports only when dependencies and configuration permit |
| Middleware/refund logic | Focused unit checks, then integration checks against a disposable database when needed |
| Schema/security | Inspect current schema and identity contracts; use an isolated database before live changes |
| Memory/document retrieval | Check namespaces/configuration locally; distinguish these checks from actual embedding/store calls |

Full agent entry imports may construct provider clients and require credentials. Imports do not prove successful model calls or database behavior. Keep unit/static, disposable-database, external-service, and live checks distinct in reports. Run ingestion or destructive/reset commands only within the authorized task.

Example: a refund-rule change needs a focused rule check; a documentation-only update needs link and source review. Do not run external services just to validate a map.

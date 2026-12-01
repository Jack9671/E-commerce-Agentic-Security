# Independent backend teams, one LangHost deployment

**Table of Contents**

- 1. Ownership and shared contracts
- 2. Install and run locally
- 3. Verify and deploy later

## 1. Ownership and shared contracts

| Root | Owns | Public integration interface |
| --- | --- | --- |
| [agent](agent/) | Native graph factories and authentication, tools, middleware, memory, documents, diagnostics, agent database pools | `agent_api.bootstrap`: `register_routes`, `lifespan`, `close_resources`, `create_app`, `preflight` |
| [fastapi](fastapi/) | The 32 storefront operations, compatibility forms, authentication, commerce transactions, traditional database pools | `traditional_api.bootstrap`: the same five bootstrap functions |

Neither team imports the other team's implementation or shared startup files. Each team can install, import, run, and test its own package independently. Root [app.py](app.py) imports public bootstrap facades, and [auth.py](auth.py) forwards the agent authentication entrypoint. Each lifecycle runs once; agent work drains before traditional resources close. Root [serve.py](serve.py), [langgraph.json](langgraph.json), and [Dockerfile](Dockerfile) compose one LangHost deployment without a third installable package. Combined reload watches shared files and both source roots while excluding test workspaces and generated files; standalone reload watches only the owning team's source.

Both teams connect directly to the same centralized business schema. The canonical tables, constraints, and row-level policies remain under [SQL initialization](../script/postgresql_initialization/). The agent's packaged schema snapshot must match the canonical table script byte for byte. Conversation persistence remains a separate PostgreSQL database because LangHost and commerce use incompatible meanings of `public.store`.

Shared contracts are the schema, bearer-token issuer/audience/signature settings, current-account lookup, monetary serialization, and public request/response shapes. Actor identity never comes from a model or request body. Each package owns its own verification and transaction adapters; cross-package refund races verify that the shared database still commits one credit. A policy or schema migration must pass both teams' checks.

Example: changing a prompt in `agent` requires no traditional endpoint edit. Changing a shared database column is a contract change and requires compatible consumers. One final LangHost process shares dependency compatibility, capacity, and process failure behavior.

The FastAPI team folder retains the `traditional_api`, `traditional_services`, and `traditional_database` Python namespaces and `project-a-traditional` distribution name. The installed framework still imports as `fastapi`. Tests and helpers import their actual owners directly. Shared private `.env` and `.env.local` files live at the backend root and are never copied into images. Team packages also support their own optional package-root settings for direct callers; server commands select files explicitly or use injected deployment settings.

## 2. Install and run locally

Run from the repository root using Python 3.11. Keep tools, environments, and package caches on D:.

```powershell
& backend/.venv-langhost/Scripts/python.exe -m pip install --cache-dir backend/.pip-cache -c backend/constraints-langhost.txt -r backend/requirements-dev.txt -e './backend/agent[server,dev]' -e './backend/fastapi[dev]' # Install both teams and shared test tools.
& backend/.venv-langhost/Scripts/python.exe -m pip check # Verify the combined dependency set.
Push-Location backend # Resolve shared startup and local configuration.
& ./.venv-langhost/Scripts/python.exe serve.py --local --reload # Serve the combined backend at http://127.0.0.1:2024.
Pop-Location # Return to the repository root after stopping the server.
```

For independent development, open separate PowerShell terminals at the repository root:

```powershell
& backend/.venv-langhost/Scripts/python.exe -m traditional_api.serve --env-file backend/.env.local --port 8000 --reload # Run only traditional FastAPI endpoints.
& backend/.venv-langhost/Scripts/python.exe -m agent_api.serve --local --port 2025 --reload # Run only the native agent server and agent management endpoints.
```

An independent traditional environment needs only `backend/fastapi[dev]`; an independent agent environment needs only `backend/agent[server,dev]` and its pinned server constraints. The shared environment above is a convenient integration environment, not a dependency between teams.

Root `pyproject.toml` configures shared tests only. Combined startup uses `python serve.py` from this directory; former package-based startup commands are retired without aliases. Root requirements and constraints supply the deployment dependency union.

For separate local origins, set frontend `VITE_API_BASE_URL=http://127.0.0.1:8000` and `VITE_AGENT_API_BASE_URL=http://127.0.0.1:2025`. Omit the second value for combined serving; agent calls then use the main origin. Configure both servers to allow the actual Vite origin. Agent-only serving and the optional Compose app both use port 2025 by default, so run only one of those workflows at a time.

Follow the existing [local guide](local_deployment_guide.md) for the guarded Docker database configuration. Starting either application never initializes, resets, or repairs the business schema.

## 3. Verify and deploy later

```powershell
& backend/.venv-langhost/Scripts/python.exe -m pytest -c backend/fastapi/pyproject.toml backend/fastapi/agent_workspace/tests -q # Run standalone traditional contracts.
& backend/.venv-langhost/Scripts/python.exe -m pytest -c backend/agent/pyproject.toml backend/agent/agent_workspace/tests -q # Run standalone agent contracts.
& backend/.venv-langhost/Scripts/python.exe -m pytest -c backend/pyproject.toml backend/agent_workspace/tests -m 'not integration' -q # Run shared unit and package-boundary checks.
& backend/.venv-langhost/Scripts/python.exe backend/agent_workspace/helpers/run_langhost_checks.py # Use generated disposable databases for actual LangHost regressions.
docker build -f backend/Dockerfile -t project-a-langhost:isolated backend # Build the combined deployment image.
```

The shared runner rejects unmarked or remote database targets. Tests and helpers belong in their `agent_workspace`; disposable evidence belongs in ignored `artifacts`.

[Render configuration](../render.yaml) deploys one Docker web service and its Redis coordination service. LangHost provides built-in conversation/run APIs and loads the custom combined FastAPI application. Traditional endpoints retain their URLs; `/api/optimaval/*` remains agent-owned. The two packages share one public HTTPS origin in this deployment.

Use the [Render guide](production_deployment_guide.md) for later deployment. Building an image or validating the Blueprint does not establish that Render, Vercel, Supabase, or live model providers work.

Geoapify readable location uses the backend-only `GEOAPIFY_API_KEY` from the explicitly selected local profile or injected deployment environment. Keep it out of Vite variables. Missing configuration disables address lookup only; chat can still use consented coordinates. The agent team owns the endpoint and provider adapter. See the [agent API guide](agent_workspace/memory/agent_server.md).

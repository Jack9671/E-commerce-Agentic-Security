# Backend map

**Table of Contents**

- 1. Read only what the task needs
- 2. Backend source map
- 3. Related scripts and configuration
- 4. Workspace ownership and maintenance

## 1. Read only what the task needs

Follow the [root guidance](../../AGENTS.md), then select a topic:

| Topic note | Use for |
| --- | --- |
| [Agent architecture](memory/agent_architecture.md) | Entry points, middleware order, context, state, model, and skills |
| [Data and security](memory/data_and_security.md) | Refund writes, schema, signed reader identity, quotas, runtime memory, ingestion |
| [Development and validation](memory/development_and_validation.md) | Environment, imports, configuration gaps, and check selection |
| [Agent Server and API](memory/agent_server.md) | Packaging, authentication, form endpoints, local launch, and cloud readiness |
| [Local deployment guide](../local_deployment_guide.md) | Primary LangHost workflow, Docker dependencies, canonical synthetic seed, and chapter checklists |
| [Render deployment guide](../production_deployment_guide.md) | Free Render demonstration, separate Supabase conversation project, secrets, and cloud verification |
| [Testing guide](TESTING.md) | Where to put and how to document reusable backend checks |

These notes describe inspected source. They do not establish that a deployment or external service works.

## 2. Backend source map

Paths in this table are relative to `backend`.

| Source | Responsibility / important symbol |
| --- | --- |
| [fastapi/api_contract_doc](../fastapi/api_contract_doc) | Entry point to the selected native API contract tab; follow it and update affected contract passages when traditional API behavior changes |
| [agent/src/agent/agent_with_security_control.py](../agent/src/agent/agent_with_security_control.py) | Exports `agent_with_security_control`; assembles enabled controls and the `BudgetedGraph` wrapper |
| [agent/src/agent/_internal/model.py](../agent/src/agent/_internal/model.py) | `get_answer_model`, thinking modes, reasoning replay, shared `llm` |
| [schema/context.py](../agent/src/agent/_internal/schema/context.py) | Trusted per-run `MyAgentContext` |
| [schema/my_agent_state.py](../agent/src/agent/_internal/schema/my_agent_state.py) | Checkpointed `MyAgentState` and message reducer |
| [custom_middlewares/user_context_engineer](../agent/src/agent/_internal/custom_middlewares/user_context_engineer/) | System prompt, trusted user/time/location context, model selection |
| [custom_middlewares/per_role_skills_scope_enforcement](../agent/src/agent/_internal/custom_middlewares/per_role_skills_scope_enforcement/) | Role-specific skill advertising and access checks |
| [custom_middlewares/business_policy_enforcement](../agent/src/agent/_internal/custom_middlewares/business_policy_enforcement/) | Refund eligibility/ownership checks and tool decision artifacts |
| [custom_middlewares/search_toolkit](../agent/src/agent/_internal/custom_middlewares/search_toolkit/) | Internet, database, runtime-memory, and uploaded-document search |
| [custom_middlewares/long_term_memory](../agent/src/agent/_internal/custom_middlewares/long_term_memory/) | Delayed account-scoped reflection, persistence, search index, and reset |
| [custom_middlewares/redact_pii](../agent/src/agent/_internal/custom_middlewares/redact_pii/) | Shared personal-data detectors and conditional redaction |
| [custom_middlewares/agent_action_budget](../agent/src/agent/_internal/custom_middlewares/agent_action_budget/) | Run concurrency, account token windows, model/tool invocation caps |
| [custom_middlewares/custom_middleware_template](../agent/src/agent/_internal/custom_middlewares/custom_middleware_template/) | Example middleware/tool scaffolding; not assembled by the deployed graph |
| [Customer refund skill](../agent/src/agent/_internal/skills/customer/submit-refund-complaint/) | `SKILL.md` and `tools.py`: schema inspection and `request_customer_refund` |
| [Seller refund skill](../agent/src/agent/_internal/skills/seller/resolve-refund-complaint/) | `SKILL.md` and `tools.py`: schema inspection and `approve_customer_refund_complaint` |

The [package guide](../README.md) defines two independent roots: [agent](../agent/) and [fastapi](../fastapi/). Neither team imports the other implementation or root composition files. Each owns its authentication, services, pools, dependencies, and package tests. Root [app.py](../app.py) composes public bootstrap facades and enters each lifecycle once. Both teams use the canonical centralized schema; shared-schema changes require both check sets.

[Image prompts](../agent/src/agent/_internal/images.py) validate inline native image blocks before queueing and model work, preserve owned saved thumbnails, and keep encoded pixels outside text redaction and reflection. See the [agent interface note](memory/agent_server.md) for limits and wire compatibility.

The [combined custom API](../app.py) registers [32 traditional routes](../fastapi/src/traditional_api/commerce.py), compatibility routes, health, and [eight agent-owned management operations](../agent/src/agent_api/optimaval.py). Native conversations and runs remain LangHost built-ins. [Reverse geocoding](../agent/src/agent_services/geocoding.py) resolves opted-in browser coordinates through the agent-owned management router; its backend-only Geoapify key is optional and failures leave coordinate sharing usable. [Agent services](../agent/src/agent_services/) own tools' transaction adapters, document indexing, conversation inspection, and store setup; [traditional services](../fastapi/src/traditional_services/) own storefront transactions. Tests and helpers import owners directly. [Server factories](../agent/src/agent/server.py) preserve graph IDs, identity, and leases. See [Agent Server and API](memory/agent_server.md) for the wire contracts and verification boundary.

Refund eligibility is limited to the three conditions in `POL-RF-001`; `POL-RF-002` explains seller ownership/pending denials. The middleware expands internal service policy identifiers into full agent messages while HTTP errors remain concise. Delivery/other complaints retain account security and validation but have no order-status eligibility or pending-only review restriction. The native traditional API contract is Version 2.2, with these changes in red; see [Agent Server and API](memory/agent_server.md) for its link and verification boundary. See [data and security](memory/data_and_security.md) for the selected order transition and payment-proof boundary.

## 3. Related scripts and configuration

- [PostgreSQL initialization](../../script/postgresql_initialization/) owns business schema, synthetic data, reader grants, signed identity verification, and row-level policies. Read the [data/security note](memory/data_and_security.md) before changes.
- [Document ingestion](../../script/rag_initialization/) contains shared and seller document loaders; the customer branch currently contains only a text asset.
- Each team has its own `requirements.txt` and `pyproject.toml`. Root [requirements](../requirements.txt) and [constraints](../constraints-langhost.txt) retain the deployment dependency union. Root [pyproject.toml](../pyproject.toml) configures shared tests only; [requirements-dev.txt](../requirements-dev.txt) supplies their tools. Root [langgraph.json](../langgraph.json) registers the protected server factory, graph authentication, and the custom app.
- `backend/.env` holds cloud business/provider settings and the separate conversation `DATABASE_URI`; `.env.local` holds disposable Docker settings. Do not copy secrets into notes. [The example file](../.env.example) documents placeholders, including the separate application JWT signing secret.
- Use `backend/.venv-langhost`; the old `backend/.venv` was removed at the user's request. Verify interpreter availability in each checkout.
- [Schema preflight](../fastapi/src/traditional_services/prerequisites.py) reports missing canonical columns/uniqueness guards before serving; it never initializes or repairs the business database. [HTTP settings](../http_settings.py) supplies LangHost's exact-origin CORS policy, including explicitly approved Vercel origins.
- [Login request validation](../fastapi/src/traditional_api/models.py) accepts canonical seeded customer/seller identifiers at `market-demo.local` for existing-account login only. Registration keeps strict email validation; seed plaintext password placeholders still require explicit Argon2 preparation.
- [Synthetic login helper](helpers/synthetic_logins.py) inspects selected business profiles by default and upgrades only matching seed placeholders with `--apply`; fresh local setup prepares all canonical seed accounts without renaming their emails.

Example: a refund approval task starts with the seller skill and business-policy middleware, then the schema/security note. A model-setting task starts with the architecture note and model module.

## 4. Workspace ownership and maintenance

Keep backend project memory under `memory`. Team tests belong in their package's `agent_workspace`; shared integration, runtime, and script tests belong under this workspace, following [TESTING.md](TESTING.md). Generated output belongs under ignored `artifacts`.

After verified work, consolidate the affected topic in place according to the root rules. Update this map when responsibilities or source paths change. The [Agent Server/API note](memory/agent_server.md) owns backend contract guidance; the connected React frontend has its own [map](../../frontend/agent_workspace/AGENTS.md) and [workflow](../../frontend/README.md). Live cloud deployment is separate from local checks.

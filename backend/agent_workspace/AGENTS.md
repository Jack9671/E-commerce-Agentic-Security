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
| [Testing guide](TESTING.md) | Where to put and how to document reusable backend checks |

These notes describe inspected source. They do not establish that a deployment or external service works.

## 2. Backend source map

Paths in this table are relative to `backend`.

| Source | Responsibility / important symbol |
| --- | --- |
| [src/agent/agent_with_security_control.py](../src/agent/agent_with_security_control.py) | Exports `agent_with_security_control`; assembles enabled controls and the `BudgetedGraph` wrapper |
| [src/agent/agent_without_security_control.py](../src/agent/agent_without_security_control.py) | Exports `agent_without_security_control`; comparison variant with security controls disabled |
| [src/agent/_internal/model.py](../src/agent/_internal/model.py) | `get_answer_model`, thinking modes, reasoning replay, shared `llm` |
| [schema/context.py](../src/agent/_internal/schema/context.py) | Trusted per-run `MyAgentContext` |
| [schema/my_agent_state.py](../src/agent/_internal/schema/my_agent_state.py) | Checkpointed `MyAgentState` and message reducer |
| [custom_middlewares/user_context_engineer](../src/agent/_internal/custom_middlewares/user_context_engineer/) | System prompt, trusted user/time/location context, model selection |
| [custom_middlewares/per_role_skills_scope_enforcement](../src/agent/_internal/custom_middlewares/per_role_skills_scope_enforcement/) | Role-specific skill advertising and access checks |
| [custom_middlewares/business_policy_enforcement](../src/agent/_internal/custom_middlewares/business_policy_enforcement/) | Refund eligibility/ownership checks and tool decision artifacts |
| [custom_middlewares/search_toolkit](../src/agent/_internal/custom_middlewares/search_toolkit/) | Internet, database, runtime-memory, and uploaded-document search |
| [custom_middlewares/long_term_memory](../src/agent/_internal/custom_middlewares/long_term_memory/) | Delayed account-scoped reflection, persistence, search index, and reset |
| [custom_middlewares/redact_pii](../src/agent/_internal/custom_middlewares/redact_pii/) | Shared personal-data detectors and conditional redaction |
| [custom_middlewares/agent_action_budget](../src/agent/_internal/custom_middlewares/agent_action_budget/) | Run concurrency, account token windows, model/tool invocation caps |
| [custom_middlewares/custom_middleware_template](../src/agent/_internal/custom_middlewares/custom_middleware_template/) | Example middleware/tool scaffolding; not assembled by the two entry points |
| [Customer refund skill](../src/agent/_internal/skills/customer/submit-refund-complaint/) | `SKILL.md` and `tools.py`: schema inspection and `request_customer_refund` |
| [Seller refund skill](../src/agent/_internal/skills/seller/resolve-refund-complaint/) | `SKILL.md` and `tools.py`: schema inspection and `approve_customer_refund_complaint` |

The [custom API](../src/api/app.py) mounts account registration/login and protected refund form routes inside Agent Server. [Services](../src/services/) own authentication and transactional refund operations; [database connections](../src/database/connection.py) are shared by these services. [Server factories](../src/agent/server.py) expose both compiled graph variants with verified account context. See [Agent Server and API](memory/agent_server.md) for contracts and launch commands. `src/tests` remains an unused placeholder; put tests in this workspace.

## 3. Related scripts and configuration

- [PostgreSQL initialization](../../script/postgresql_initialization/) owns business schema, synthetic data, reader grants, signed identity verification, and row-level policies. Read the [data/security note](memory/data_and_security.md) before changes.
- [Document ingestion](../../script/rag_initialization/) contains shared and seller document loaders; the customer branch currently contains only a text asset.
- [requirements.txt](../src/requirements.txt) lists Python dependencies. [pyproject.toml](../src/pyproject.toml) provides setuptools packaging and development dependencies; [langgraph.json](../src/langgraph.json) registers both server factories, graph authentication, and the custom app.
- `backend/src/.env` is local configuration; do not read or copy its secrets into notes. [The example file](../src/.env.example) documents placeholders, including the separate application JWT signing secret.
- A local `backend/.venv` exists in the inspected checkout; verify it rather than assuming it exists or has usable dependencies in a new session.

Example: a refund approval task starts with the seller skill and business-policy middleware, then the schema/security note. A model-setting task starts with the architecture note and model module.

## 4. Workspace ownership and maintenance

Keep backend project memory under `memory` and all agent-written backend/script tests under this workspace, following [TESTING.md](TESTING.md). Generated output belongs under ignored `artifacts`.

After verified work, consolidate the affected topic in place according to the root rules. Update this map when responsibilities or source paths change. The [Agent Server/API note](memory/agent_server.md) owns the current backend contract. Frontend application code is not implemented; its files were explicitly left unchanged for this backend task.

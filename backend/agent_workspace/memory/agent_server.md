# Agent Server and application API

**Table of Contents**

- 1. Local setup and launch
- 2. Application API contract
- 3. Graph identity and execution
- 4. Memory and resource lifetime
- 5. Cloud deployment and verification limits

## 1. Local setup and launch

The installable project and server configuration live in `backend/src`. Runtime dependencies come from [requirements.txt](../../src/requirements.txt) through [pyproject.toml](../../src/pyproject.toml); the `dev` extra adds the local server, build tools, and focused test runner. Python 3.11 is the supported baseline.

From the repository root in PowerShell:

```powershell
& backend/.venv/Scripts/python.exe -m pip install -e './backend/src[dev]' # Install the backend and development tools.
$env:PYTHONUTF8 = '1' # Let the command-line tool print Unicode on Windows.
& backend/.venv/Scripts/langgraph.exe dev --config backend/src/langgraph.json --no-browser # Run Agent Server on loopback port 2024.
```

Supply settings through process environment variables or an ignored `backend/src/.env`, following [.env.example](../../src/.env.example). [The shared loader](../../src/services/settings.py) never overrides already supplied variables. Required application settings are `APP_JWT_SECRET` (a separate random secret of at least 32 bytes), the `POSTGRES_*` backend credentials, and the configured provider credentials. Access tokens default to 60 minutes. The JWT signing secret must differ from `APP_RLS_SIGNING_KEY`.

Secure database search additionally requires customer/seller reader credentials and the matching reader signing key. Embedding features require `OPENAI_API_KEY`, the existing 3072-dimensional vector schema, and the established memory/document namespaces. Business and budget tables must be initialized separately using the canonical scripts; starting the server does not initialize the business database. Store initialization can apply its existing LangGraph store migrations on first use.

Remove obsolete `LANGSMITH_AGENT_ID` and `LANGSMITH_AGENT_ENVIRONMENT` settings inherited from the older direct-invocation setup. Agent Server manages its own address. Use `LANGSMITH_PROJECT` for a tracing project. Never place real credentials in `langgraph.json`, package resources, logs, or test fixtures. [.dockerignore](../../src/.dockerignore) excludes local environment files from the container build context.

## 2. Application API contract

[The custom app](../../src/api/app.py) is mounted through `http.app` in [langgraph.json](../../src/langgraph.json). Its documentation is `/api/docs`, with schema `/api/openapi.json`. It does not replace the native graph API documentation.

| Endpoint | Body | Result |
| --- | --- | --- |
| `GET /api/health` | None | `200`, `{"status":"healthy"}` |
| `POST /api/auth/signup` | `name`, `email`, `password`, `role`; sellers also need `store_name`, with optional `store_address` | `201`, public account details, plus `store_id` for seller registration |
| `POST /api/auth/login` | `email`, `password` | `200`, `access_token`, `token_type`, `expires_in`, and `account` |
| `POST /api/request_customer_refund` | `order_id`, `description` | `201`, `complaint_id`, `status=pending`, `order_status=delivered_complaint`, `amount_vnd` |
| `POST /api/approve_customer_refund_complaint` | `complaint_id` | `200`, `complaint_id`, `status=approved`, `customer_id`, `wallet_balance_vnd` |

Requests use JSON. Both refund routes require `Authorization: Bearer <access_token>` and always enforce policy. Monetary response values are decimal strings. Unknown request fields, actor identity, amounts, and policy overrides are rejected. A customer account receives a zero-balance wallet. Seller registration creates a new store; it cannot claim an existing store. Registration and subtype creation share a transaction.

[Authentication](../../src/services/authentication.py) normalizes email addresses, hashes new passwords with Argon2, verifies signed JWT issuer/audience/expiry, and resolves current account role from PostgreSQL. Existing synthetic password placeholders cannot log in; provision actual hashes through registration or a deliberate account-maintenance operation. Refresh tokens, email verification, password reset, and server-side token revocation are outside this version.

Expected failures use `detail.code` and `detail.message`: `401` invalid authentication, `403` wrong role, `404` missing or unowned target, `409` duplicate or invalid-status refund, and `503` unavailable database. Invalid request bodies return `422` validation locations without echoing input values. Form operations call [shared refund services](../../src/services/refunds.py) directly; they do not create graph runs, call models, consume model budgets, or pause for chat review.

Example: customer 101 submits order 123 with a description. The customer ID comes from the verified token, and the refund amount comes from the locked database order. The request body contains neither value.

## 3. Graph identity and execution

[Server factories](../../src/agent/server.py) register `agent_with_security_control` and `agent_without_security_control`; both are available to every authenticated account. The comparison graph intentionally retains its disabled role, business-policy, redaction, and action-budget controls.

The public [AgentRunOptions](../../src/agent/_internal/schema/trusted_context.py) accepts memory/review preferences, timezone, optional location, and thinking mode. Defaults are memory enabled, review disabled, `UTC`, no address, and thinking `off`. Caller-supplied `user_id`, `role`, and budget flags are rejected. A task-local internal `MyAgentContext` combines these preferences with the authenticated identity and the fixed graph budget mode. Tools, middleware, and summaries resolve that same trusted context; it never becomes model-authored actor identity.

[Graph authentication](../../src/api/agent_auth.py) reuses the form token verifier. Thread ownership metadata is overwritten on creation, and owner filters apply to thread/run access, review/resume, deletion, and cancellation. Users can inspect both default assistants. Administrative assistant changes, direct store operations, crons, and raw thread-state updates are denied. `http.enable_custom_route_auth=false` is intentional: custom FastAPI refund routes enforce their own dependencies using the same verifier, while login/signup/health remain public. The graph API uses the configured LangGraph auth hooks. LangSmith Studio auth fallback is disabled; use application bearer credentials for graph requests.

The secure factory holds the existing database-backed concurrency lease and summary accounting scope around actual execution using an asynchronous context manager. Inspection and state reads yield the same topology without acquiring a lease. Completion, errors, cancellation, and review interrupts release the lease; resuming acquires another. Native compiled graphs are yielded without rebinding the server's private runtime configuration. Agent Server supplies its own checkpoint and default store. Existing application memory/document stores remain separate.

The direct synchronous `BudgetedGraph.invoke` / `stream` interface remains available for trusted local callers. Server model/tool wrappers and summarization have asynchronous counterparts; blocking database, filesystem, and client-construction work is offloaded.

For per-call human review, resume the pending run with a command whose `resume` is a decision such as `{"type":"approve"}`. Edits use `{"type":"edit","edited_action":{"name":"request_customer_refund","args":{"order_id":123,"description":"Edited description"}}}`. Rejections use `{"type":"reject","message":"Do not submit"}`. These are per-call decisions, not the older batched `decisions` envelope. Policy checks run on the final reviewed arguments.

## 4. Memory and resource lifetime

The [memory middleware](../../src/agent/_internal/custom_middlewares/long_term_memory/long_term_memory.py) snapshots a completed turn and schedules reflection in a server-owned `ReflectionExecutor` after 60 seconds. A later turn can replace pending reflection for the same account/thread. Logging out or closing a browser does not shut down that executor or invalidate accepted job payloads.

Clients should keep accepted runs independent of the connection: streaming run requests support `on_disconnect="continue"`; background run creation also works. Authentication tokens authorize acceptance of work, not the later reflection execution. Explicit run cancellation remains a separate operation.

[The application lifespan](../../src/api/app.py) drains reflection before closing stores and database pools on graceful shutdown. Existing process-exit cleanup remains as a fallback. Abrupt process loss can drop pending reflection because this version does not add a durable reflection queue. Multi-replica memory debouncing and account locks remain process-local; this limitation is separate from the cross-process budget tables.

## 5. Cloud deployment and verification limits

Use the existing LangSmith organization's region. Configure the deployment using `backend/src/langgraph.json` and supply application/provider/database secrets through deployment environment settings. Keep the business database reachable from the deployment and verify reader logins, row-level security, budget tables, signing keys, and vector dimensions before using real accounts. No schema migration or cloud deployment is performed by the test commands.

For a separately authorized cloud deployment, connect the repository in LangSmith's Agent Servers view, select `backend/src/langgraph.json` as the configuration path, add deployment secrets, and build the revision. The command-line alternative is `backend/.venv/Scripts/langgraph.exe deploy --config backend/src/langgraph.json`, using the intended LangSmith organization and its deployment-enabled account. Keep the local `.env` out of the image; application secrets must also be configured for the deployed runtime. The standard Serverless configuration is suitable for the initial single-replica validation; retained reflection jobs are still subject to the process-loss limitation above.

Build and inspect locally before cloud deployment:

```powershell
& backend/.venv/Scripts/python.exe -m build --wheel --no-isolation --outdir backend/agent_workspace/artifacts/dist backend/src # Build the installable package.
& backend/.venv/Scripts/langgraph.exe up --config backend/src/langgraph.json # Validate the container with Docker running and suitable LangSmith credentials.
```

After deployment, verify public health, register synthetic customer/seller accounts, log in, inspect both assistants, run a conversation, verify cross-account denial, submit and approve a synthetic refund, repeat approval to confirm conflict, and disconnect during a memory-enabled run. Verify final wallet, lease, and token counters and later memory completion. Record the deployed revision and separate actual cloud checks from local results.

The current checkout has passed native local Agent Server integration with deterministic model/embedding adapters and real temporary PostgreSQL. These checks prove routing, authentication, ownership, review/resume, transaction behavior, and job lifetime; they do not prove live provider access, existing remote database configuration, or a cloud deployment. Docker/container validation requires a running Docker daemon. Consult [TESTING.md](../TESTING.md) for executable checks and their exact dependency substitutions.

# Agent Server and application API

**Table of Contents**

- 1. Local setup and launch
- 2. Application API contract
- 3. Graph identity and execution
- 4. Memory and resource lifetime
- 5. Cloud deployment and verification limits

## 1. Local setup and launch

The [backend ownership guide](../../README.md) defines two independent team packages, shared root startup files, and all three launch modes. LangHost is the combined serving path. Install the packages with the pinned [constraints-langhost.txt](../../constraints-langhost.txt) in `backend/.venv-langhost`. Root requirements-dev.txt supplies shared test/build tools; the root pyproject.toml configures tests without defining another distribution. Python 3.11 is the supported baseline. Follow the chapter checklists in the [local guide](../../local_deployment_guide.md) and [Render guide](../../production_deployment_guide.md).

The [local helper](../helpers/local_deployment.py) generates ignored `.env.local` without reading the existing remote `.env`, starts the named [Compose stack](../../compose.local.yaml), and applies canonical scripts to `project_a_local`. It creates a separate `project_a_conversations_local` database and Redis service. Only loopback targets and explicit disposable database names are allowed. Setup is idempotent after its success marker; reset removes only this named stack's volumes. The seeded demo uses actual eligible order ownership and Argon2 login hashes rather than synthetic password placeholders.

Primary startup is `python serve.py --local --reload` from `backend` using `.venv-langhost`. [The startup module](../../serve.py) selects configuration before clients, enforces separate business/conversation targets, chooses the Windows selector event loop required by Psycopg, and enters the real LangHost CLI. The [version-pinned ASGI bridge](../../agent/src/agent_api/langhost_app.py) bypasses request-store access for lifespan handshakes, supplies strict JSON serialization for server-created custom users, and carries request preferences around API 0.11.1 factory execution. [The codec/context holder](../../agent/src/agent_services/langhost_compat.py) preserves verified role and account identity in the PostgreSQL queue. Factories still validate preferences and supply fixed graph controls; the fallback is task-local and cleared on every exit. These bridges are required by the published 0.11.1 stack and must be regression-tested before removal during upgrades. The standalone agent configuration retains `dependencies: ["."]`; the root combined configuration lists the two team packages. The pinned parser requires a nonempty dependency list even when distributions are installed.

The optional `official-dev` extra retains the official development-server alternative, but it must be installed in its own deliberately created environment. The old `backend/.venv` was removed at the user's request. Daily development and current integration tests use `.venv-langhost` and the combined `serve.py` entrypoint.

Supply settings through process environment variables or an explicitly selected ignored `backend/.env`, following [.env.example](../../.env.example). Root [startup](../../serve.py) never overrides injected deployment variables and disables implicit dotenv loading. Each team owns its direct-caller settings loader. Required application settings are `APP_JWT_SECRET` (a separate random secret of at least 32 bytes), the `POSTGRES_*` backend credentials, and the configured provider credentials. Access tokens default to 60 minutes. The JWT signing secret must differ from `APP_RLS_SIGNING_KEY`.

Cloud connections share `.env`: `POSTGRES_*` targets the business project and `DATABASE_URI` targets the separate conversation project. Use `--env-file .env` explicitly for cloud operator commands; `--local` continues to select `.env.local` for Docker databases. The Render preparation helper reads both connections from `.env` by default and writes prepared settings to the same ignored file. Render receives variables through its Environment settings, while the Docker image excludes private files.

The startup command resolves the selected configuration and changes into its parent before loading authentication and the custom app. The packaged default works from the repository root as well as `backend`; custom `--config` paths use the same rule.

Secure database search additionally requires customer/seller reader credentials and the matching reader signing key. Embedding features require `OPENAI_API_KEY`, the existing 3072-dimensional vector schema, and the established memory/document namespaces. Business and budget tables must be initialized separately using the canonical scripts; starting the server does not initialize the business database. Store initialization can apply its existing LangGraph store migrations on first use.

Remove obsolete `LANGSMITH_AGENT_ID` and `LANGSMITH_AGENT_ENVIRONMENT` settings inherited from the older direct-invocation setup. Agent Server manages its own address. Use `LANGSMITH_PROJECT` for a tracing project. Never place real credentials in `langgraph.json`, package resources, logs, or test fixtures. [.dockerignore](../../.dockerignore) excludes local environment files from the container build context.

## 2. Application API contract

[The custom app](../../app.py) is mounted through `http.app` in [the runtime configuration](../../langgraph.json). Its documentation is `/api/docs`, with schema `/api/openapi.json`. It does not replace the native graph API documentation.

Start contract work at [api_contract_doc](../../fastapi/api_contract_doc), the repository pointer to the selected native Google Docs tab. Follow that contract for traditional frontend/backend interfaces and update affected passages when behavior changes. Keep added or replacement passages red (`#FF0000`), use a revision guard, and read back the changed content and formatting. Recheck the live document before editing; recorded version numbers are snapshots.

[commerce.py](../../fastapi/src/traditional_api/commerce.py) implements all 32 primary traditional endpoints; [commerce_models.py](../../fastapi/src/traditional_api/commerce_models.py) supplies strict requests and explicit response schemas. The selected [native Google Docs contract tab](https://docs.google.com/document/d/1y5LaxJCfi95gxJpgu45zMJI1Oj2PKtoreVNIlEdf5qo/edit?tab=t.n9sctocklznf) is Version 2.2, with new/replacement passages in red. It documents refund-only eligibility, repeated non-refund reviews, and the selected absence of payment-proof checks. A guarded update and native readback verified all 35 revised passages in red and preserved the paragraph/table structure; this revision has no new PDF layout verification. The frontend [typed client](../../../frontend/src/lib/api.ts) and [workflow](../../../frontend/README.md) use these routes:

| Area | Operations | Service |
| --- | --- | --- |
| Authentication | Customer/seller register and login, me, logout (6) | [authentication](../../fastapi/src/traditional_services/authentication.py), [business profiles](../../fastapi/src/traditional_services/business.py) |
| Storefront | Store search, filtered/paginated items, item detail (3) | [catalog](../../fastapi/src/traditional_services/catalog.py) |
| Addresses | List, create, replace, delete, set/unset default (5) | [addresses](../../fastapi/src/traditional_services/addresses.py) |
| Customer orders | Create, pay, list, detail, cancel (5) | [orders](../../fastapi/src/traditional_services/orders.py) |
| Customer complaints | Submit, list, detail (3) | [complaints](../../fastapi/src/traditional_services/complaints.py) |
| Seller portal | Store, inventory CRUD, orders/fulfillment, complaints/review, refunds (10) | catalog, orders, complaints |

Registration/login return token_type, expires_in, access_token, and the complete role-specific profile. Passwords are 8–128 characters. Logout returns 204 and means client token disposal. Money is a two-fractional-digit decimal string. Item gender/category are nullable read-only prefix derivations; address district_name is optional/nullable.

[LoginRequest](../../fastapi/src/traditional_api/models.py) accepts existing canonical `customer<number>@market-demo.local` and `seller<number>@market-demo.local` identifiers in both traditional portals and compatibility login. Registration retains strict `EmailStr` validation. [Synthetic credential preparation](../helpers/synthetic_logins.py) converts only exact `default_<account_id>` placeholders on matching canonical identities; existing hashes and real registrations are preserved. Fresh local setup invokes it while retaining canonical emails. Existing databases require an explicit environment-file selection and `--apply`; inspection is the default. Login never converts or accepts plaintext stored credentials automatically.

The following compatibility routes retain their earlier shapes, alongside the public health response:

| Endpoint | Body | Result |
| --- | --- | --- |
| `GET /api/health` | None | `200`, `{"status":"healthy"}` |
| `POST /api/auth/signup` | `name`, `email`, `password`, `role`; sellers also need `store_name`, with optional `store_address` | `201`, public account details, plus `store_id` for seller registration |
| `POST /api/auth/login` | `email`, `password` | `200`, `access_token`, `token_type`, `expires_in`, and `account` |
| `POST /api/request_customer_refund` | `order_id`, `description` | `201`, `complaint_id`, `status=pending`, `order_status=delivered_complaint`, `amount_vnd` |
| `POST /api/approve_customer_refund_complaint` | `complaint_id` | `200`, `complaint_id`, `status=approved`, `customer_id`, `wallet_balance_vnd` |

Requests use JSON. Both refund routes require `Authorization: Bearer <access_token>` and always enforce policy. Unknown request fields, actor identity, amounts, and policy overrides are rejected. Every newly registered customer receives 10000000.00 VND through either signup interface; existing balances are unchanged. Seller registration creates a new store and accepts optional seller_notes; it cannot claim an existing store. Account and subtype creation share one transaction.

Orders reserve stock in pending status without spending funds. Only customer payment debits the stored total, including 30000.00 shipping. Pending cancellation restores stock only; paid cancellation also returns the full total once. Sellers advance paid -> shipped -> delivered. Every complaint submission marks the order delivered_complaint. Refund submissions require ownership, no pending/approved refund, and delivered or delivered_complaint status. Delivery/other complaints have no order-status eligibility and may be reviewed repeatedly by the owning seller; account security remains enforced. Protected approved refunds insert one refund_transaction and credit the full saved amount once; non-refund reviews do not change wallets. No payment-proof condition was added. [Data/security](data_and_security.md) describes locking, rollback, and comparison behavior.

[Schema preflight](../../fastapi/src/traditional_services/prerequisites.py) refuses missing canonical business columns/uniqueness guards before the server starts. It performs no reset, seed, wallet backfill, or historical-record repair. [CORS settings](../../http_settings.py) configure the real LangHost outer middleware before import; local Vite origins are exact defaults, and deployed/preview Vercel origins must be explicitly supplied through CORS_CONFIG. The image excludes all private environment files.

[Authentication](../../fastapi/src/traditional_services/authentication.py) normalizes email addresses, hashes new passwords with Argon2, verifies signed JWT issuer/audience/expiry, and resolves current account role from PostgreSQL. Existing synthetic password placeholders cannot log in; provision actual hashes through registration or a deliberate account-maintenance operation. Refresh tokens, email verification, password reset, and server-side token revocation are outside this version.

Expected failures use `detail.code` and `detail.message`: `401` invalid authentication, `403` wrong role, `404` missing or unowned target, `409` duplicate/invalid status, insufficient_wallet_balance, default_address_exists, or item_in_orders, and `503` unavailable database. Invalid request bodies return `422` validation locations without echoing input values. Traditional operations call services directly; they do not create graph runs, call models, consume model budgets, or pause for chat review. [Traditional refund adapters](../../fastapi/src/traditional_services/refunds.py) call traditional complaint operations. Agent tools use agent-owned transaction adapters against the same schema; cross-package tests enforce matching safeguards.

Example: customer 101 submits order 123 with a description. The customer ID comes from the verified token, and the refund amount comes from the locked database order. The request body contains neither value.

Image prompts use the existing native run `input.messages[].content` field: a text string for old clients, or text/inline `image_url` blocks for image clients. [Image policy](../../agent/src/agent/_internal/images.py) validates JPEG/PNG/WebP bytes, at most four images per message, five MiB each, 8192 pixels per side, twenty megapixels, and no animation or external URLs. Native authentication rejects invalid images before queueing; the protected graph validates saved input before model work. The complete provider request is limited to 32 MiB, including tools and previous images. Exceeding this limit requires a new conversation rather than silently dropping images. Private display records add optional `images: [{url}]`; checkpoints and display history retain images under existing conversation ownership, without another upload endpoint or business-schema migration. The pinned runtime may return an empty state with HTTP 200 for an unowned checkpoint; it must expose no saved values or images.

Text redaction preserves inline image bytes, including the pinned PII stream transformer. Secure mode does not perform visual redaction. Reflection replaces image blocks with a text placeholder; diagnostics retain token measurements rather than image data. Image token estimates use the provider's 1024-token upper bound, while actual provider usage remains authoritative. No traditional API contract changes accompany this native agent feature.

## 3. Graph identity and execution

[The server factory](../../agent/src/agent/server.py) registers only `agent_with_security_control`. Its historical identifier and `security_mode: secure` metadata remain internal compatibility details. Removed-mode creation and retired assistant reads/runs are rejected. The pinned LangHost catalog bridge filters search/count to the registered graph so inactive persisted assistant rows remain hidden without deleting runtime data. The product UI exposes no mode labels.

Public [AgentRunOptions](../../agent/src/agent/_internal/schema/trusted_context.py) accepts only timezone, optional location, and thinking mode. Defaults are `UTC`, unavailable location, and thinking `off`; the browser sends its timezone. Identity and the removed memory/review/budget flags are rejected. Both constructions enable memory and mandatory refund review; Secure alone installs budgets. Task-local trusted identity remains server controlled.

[Graph authentication](../../agent/src/agent_api/agent_auth.py) uses the agent-owned bearer verifier, which independently implements the same signature, issuer, audience, and authoritative account lookup contract as traditional login. Thread ownership metadata is overwritten on creation, and owner filters apply to thread/run access, review/resume, deletion, and cancellation. Users can inspect both default assistants. Administrative assistant changes, direct store operations, crons, and raw thread-state updates are denied. `http.enable_custom_route_auth=false` is intentional: traditional FastAPI routes use the traditional verifier and agent management routes use the agent verifier, while login/signup/health remain public. The graph API uses the configured LangGraph auth hooks. LangSmith Studio auth fallback is disabled; use application bearer credentials for graph requests.

The secure factory holds the existing database-backed concurrency lease and summary accounting scope around actual execution using an asynchronous context manager. Inspection and state reads yield the same topology without acquiring a lease. Completion, errors, cancellation, and review interrupts release the lease; resuming acquires another. Native compiled graphs are yielded without rebinding the server's private runtime configuration. Agent Server supplies its own checkpoint and default store. Existing application memory/document stores remain separate.

The direct synchronous `BudgetedGraph.invoke` / `stream` interface remains available for trusted local callers. Server model/tool wrappers and summarization have asynchronous counterparts; blocking database, filesystem, and client-construction work is offloaded.

Optimaval uses native thread/run operations through the pinned official JavaScript client in [lib/optimaval.ts](../../../frontend/src/lib/optimaval.ts). New thread metadata fixes `security_mode`; title and thinking are the only permitted metadata changes, and only while idle. Run creation checks the assistant's actual graph against that choice. Resume uses the saved thinking preference and the actual interrupt mapping: `{"command":{"resume":{"INTERRUPT_ID":{"type":"approve"}}}}`. Edits use `type=edit` plus `edited_action` with the same tool name and declared arguments; reject uses `type=reject` with optional `message`. Fixed-mode conversations reject obsolete IDs, tool changes, unrelated arguments, raw state, and command updates. Legacy native callers without Optimaval metadata retain their existing per-call shortcut format. Secure policy rechecks edited arguments.

The [Optimaval router](../../agent/src/agent_api/optimaval.py) adds eight protected operations:

| Endpoint | Behavior |
| --- | --- |
| `POST /api/optimaval/location/reverse` | Authenticated coordinates to approximate readable address; optional Geoapify configuration, no graph/model call |
| `GET /api/optimaval/usage` | Exact account token window, configured limits, and account/global Secure lease counts without other account identities |
| `GET /api/optimaval/threads/{thread_id}/diagnostics` | Owner-checked latest sanitized checkpoint measurements; no execution lease |
| `GET /api/optimaval/memory` | Exactly Semantic, Episodic, and Procedural, with entries/count/update time and process-local pending status |
| `DELETE /api/optimaval/memory/{memory_type}` | Bodyless confirmed whole-type clear; no model or embedding call |
| `GET /api/optimaval/documents` | Seller-owned public/private file metadata only |
| `POST /api/optimaval/documents` | Multipart `file` and optional `visibility=private`; complete indexing precedes activation |
| `DELETE /api/optimaval/documents/{document_id}` | Bodyless owned deletion; retrieval is disabled before text/vector cleanup |

The authenticated `POST /api/optimaval/location/reverse` accepts finite `latitude` (-90 to 90) and `longitude` (-180 to 180), rejects extra fields, and returns `address`, nullable `result_type`, and nullable `distance_metres`. [Geoapify adapter](../../agent/src/agent_services/geocoding.py) owns the fixed HTTPS request, backend-only `GEOAPIFY_API_KEY`, five-second HTTP timeout, safe errors, and provider-request log filtering. It does not call models, retain locations, or change the native `current_location_address` string contract. Missing configuration, authorization, quota, transport timeout, unavailable service, malformed data, and empty results have distinct safe codes. Frontend session memory supplies caching; no new database tables exist.

Native runs set `on_disconnect=continue`; stream joining is read-only and can use `Last-Event-ID`. Cancellation interrupts execution without undoing an already committed action. [Server-wide CORS](../../http_settings.py) permits the explicit native reconnect headers and exposes location headers while retaining exact allowed origins. Diagnostic snapshots retain actual provider usage where available, labeled estimates otherwise, and full safe display history separately from summarized model messages.

## 4. Memory and resource lifetime

The [memory middleware](../../agent/src/agent/_internal/custom_middlewares/long_term_memory/long_term_memory.py) snapshots a completed turn and schedules reflection after 60 seconds. A later turn replaces queued work for that account/thread. Whole-type clear holds the same account lock, advances a persistent generation, cancels older queued work, and removes matching derived search entries in one store batch. A running reflection finishes before clear returns; a stale accepted payload cannot restore cleared data. A later turn may learn from saved history again. Viewing and clearing make no model or embedding calls. Logout does not invalidate accepted jobs.

[Document services](../../agent/src/agent_services/documents.py) preserve existing namespaces, 3072-dimensional embeddings, and 1000/150 character chunking. Limits are 5 MiB, 50 PDF pages, 100000 extracted characters, and 128 chunks. UTF-8 text/Markdown and unencrypted text PDFs are supported; no optical character recognition or original-file download is added. Identical owner/visibility/filename/content reuses the indexed result. File locks serialize processing/deletion; failure status is sanitized and never searchable. [Store setup](../../agent/src/agent_services/store_setup.py) serializes cold cache misses and uses a PostgreSQL advisory lock for shared application-store migrations. Continue running one backend worker: memory and document operation locks remain process-local.

Clients should keep accepted runs independent of the connection: streaming run requests support `on_disconnect="continue"`; background run creation also works. Authentication tokens authorize acceptance of work, not the later reflection execution. Explicit run cancellation remains a separate operation.

[The application lifespan](../../app.py) drains reflection before closing stores and database pools on graceful shutdown. Existing process-exit cleanup remains as a fallback. Abrupt process loss can drop pending reflection because this version does not add a durable reflection queue. Multi-replica memory debouncing and account locks remain process-local; this limitation is separate from the cross-process budget tables.

## 5. Cloud deployment and verification limits

The primary prepared deployment is the root [Render Blueprint](../../../render.yaml): one free Docker web service and one same-region free Key Value service. The [Dockerfile](../../Dockerfile) runs the shared startup module, one worker, no reload, and injected `PORT` on `0.0.0.0`; `.env` files are excluded. Existing business/memory data stays in its Supabase project; conversation data needs a separate Supabase project because both runtimes have a `store` table. Operator-run conversation Alembic migrations precede deployment; checkpoint/store setup remains idempotent startup work. Free hosting sleeps and free Key Value is nonpersistent, so the guide describes a demonstration rather than continuous availability. No cloud resource provisioning or existing Supabase mutation is part of local verification.

LangSmith Cloud remains an alternative. Use the existing LangSmith organization's region. Configure the deployment using `backend/langgraph.json` and supply application/provider/database secrets through deployment environment settings. Keep the business database reachable from the deployment and verify reader logins, row-level security, budget tables, signing keys, and vector dimensions before using real accounts. No remote schema migration or cloud deployment is performed by the test commands.

For a separately authorized LangSmith deployment, use its connected repository workflow and the existing graph configuration, with secrets supplied through that service. The currently verified container path is LangHost on Render, documented in the Render guide. Build it locally with `docker build -f backend/Dockerfile -t project-a-langhost:traditional backend`, then use the disposable image test in [TESTING.md](../TESTING.md). Do not treat a local build as a cloud deployment.

After deployment, verify public health, register synthetic customer/seller accounts, log in, inspect both assistants, run a conversation, verify cross-account denial, submit and approve a synthetic refund, repeat approval to confirm conflict, and disconnect during a memory-enabled run. Verify final wallet, lease, and token counters and later memory completion. Record the deployed revision and separate actual cloud checks from local results.

The separated packages have passing independent imports, standalone startup, native/custom route checks, shared-schema race/rollback cases, and a combined Linux image smoke check. The central suite retains one pre-existing customer-policy wording assertion failure; see [TESTING.md](../TESTING.md) for exact counts and rerun boundaries. The restored local combined preview is healthy with reload watching all three source roots. Earlier bounded provider evidence is separate from this migration's deterministic checks. These checks do not prove existing Supabase configuration, all provider thinking modes, free Render peak capacity, or Vercel/Render deployment.

# Data and security

**Table of Contents**

- 1. Schema and initialization sources
- 2. Refund actions and transaction boundaries
- 3. Reader identity and database security
- 4. Agent persistence and document ingestion

## 1. Schema and initialization sources

Read the [backend map](../AGENTS.md) first. The authoritative checked-in business schema is [`create_tables.sql`](../../../script/postgresql_initialization/create_schema_and_data/create_public_schema/create_tables.sql). It defines accounts, customers/sellers, stores/items/orders, complaint subtypes, and refund transactions. Quote the table name `"order"` in SQL. Complaint status values are `pending`, `approved`, `rejected`, and `error`, with default `pending`.

[`insert_synthetic_data.sql`](../../../script/postgresql_initialization/create_schema_and_data/create_public_schema/insert_synthetic_data.sql) provides business fixtures. [`delete_tables.sql`](../../../script/postgresql_initialization/create_schema_and_data/create_public_schema/delete_tables.sql) removes business tables/types; it is not a data-preserving security reset.

The [agent-data schema](../../../script/postgresql_initialization/create_schema_and_data/create_agent_data_schema/create_agent_data_schema.sql) prepares an isolated namespace. [Action-budget tables](../../../script/postgresql_initialization/create_schema_and_data/create_agent_data_schema/create_agent_action_budget_tables.sql) hold token windows and run leases. Schema source is not proof that any configured database has been initialized.

## 2. Refund actions and transaction boundaries

| Action | Source behavior |
| --- | --- |
| [Customer request tool](../../src/agent/_internal/skills/customer/submit-refund-complaint/tools.py) | Uses trusted context account ID; inserts a pending refund complaint and linked full-order amount, then marks the order `delivered_complaint` |
| [Seller approval tool](../../src/agent/_internal/skills/seller/resolve-refund-complaint/tools.py) | Marks the complaint approved and credits the order amount to the customer's wallet |
| [Business-policy middleware](../../src/agent/_internal/custom_middlewares/business_policy_enforcement/business_policy_enforcement.py) | Secure request: customer owns order and no pending/approved refund complaint exists. Secure approval: complaint belongs to seller and is pending. Adds allow/deny tool artifacts |

Example: changing who may request a refund requires inspecting both the customer tool and its middleware rule, not only the tool description.

The [shared refund services](../../src/services/refunds.py) own authoritative policy checks and writes in one transaction through the [service connection pool](../../src/database/connection.py). Protected requests lock the order before checking for an active refund; approvals lock the complaint/order and update status and wallet together. Exceptions roll back all writes. Seller ownership joins `order.store_id` to `seller.store_id`; the order schema has no `seller_id`. The business middleware adapts service failures and decision artifacts after review, rather than checking in a separate transaction. Protected form routes always enforce these rules; the comparison graph binds its service bypass mode at tool construction.

Tools capture `RETURNING` values before later statements. The approval service credits the wallet; do not assume it also inserts a `refund_transaction` row simply because that table exists.

## 3. Reader identity and database security

[`SearchDatabaseTool`](../../src/agent/_internal/custom_middlewares/search_toolkit/tools.py) binds its access mode at construction. Secure queries use separate customer/seller reader credentials and trusted runtime account/role. The backend signs an expiring account claim with a hash-based message authentication code (HMAC); the claim is transaction-local and bound to the database login. The SQL verifier uses `session_user` and returns no identity for missing, malformed, expired, or invalid claims.

Read these scripts in their numbered order when changing database security:

- [001: Reader roles and grants](../../../script/postgresql_initialization/enforce_security/001_create_reader_roles_and_grants.sql).
- [002: Identity infrastructure](../../../script/postgresql_initialization/enforce_security/002_create_identity_auth_infrastructure.sql).
- [003: Verified identity function](../../../script/postgresql_initialization/enforce_security/003_create_verified_account_identity_function.sql).
- [004: Row-level security policies](../../../script/postgresql_initialization/enforce_security/004_enable_row_level_security_policies.sql).

Row-level security (RLS) depends on both grants and policies. Recheck the actual schema, role properties, signing-key configuration, and policies before database changes. Script 003 currently contains a fixed signing-key seed; do not copy its value into memory or treat it as verified live configuration. The [security reset](../../../script/postgresql_initialization/enforce_security/delete_security.sql) is separate from deleting business tables.

Secure database search uses read-only transactions, timeouts, prepared execution, and a 100-row response limit. Nonsecure search uses the backend login in a read-only transaction and returns all fetched rows. These describe source behavior, not proof that model-generated SQL is safe in an arbitrary deployment.

## 4. Agent persistence and document ingestion

The [budget implementation](../../src/agent/_internal/custom_middlewares/agent_action_budget/) uses `agent_data.agent_token_windows` and `agent_data.agent_run_leases`. Current source defaults are ten model calls and ten tool calls per invocation, 100,000 account tokens per 300-second window, and two account/ten global active runs. Recheck constants before changing policy. Keep account windows, invocation counters, and concurrency separate; do not describe them as one quota.

[`LongTermMemoryMiddleware`](../../src/agent/_internal/custom_middlewares/long_term_memory/long_term_memory.py) schedules account/thread reflections through LangMem's `ReflectionExecutor`, delayed by 60 seconds and replacing pending work for that thread. It uses account-scoped `agent_memory`, `agent_memory_controls`, and derived `agent_memory_search` namespaces. Secure reflection redacts personal data; nonsecure reflection does not. Accepted reflection runs independently of browser sessions. The custom app lifespan drains the executor before closing stores; pending reflection is still best-effort on abrupt worker loss. Runtime memory reset is scoped to these memory roots. This persistence is separate from repository onboarding notes and uploaded documents.

The [search toolkit](../../src/agent/_internal/custom_middlewares/search_toolkit/tools.py), runtime-memory module, and ingestion modules configure PostgreSQL stores and embeddings. They use `AGENT_DATA_DB` when configured, otherwise `POSTGRES_DB`, with an agent-data schema search path to avoid collision with business `public.store`. Check all producers and consumers together before changing embedding dimensions, fields, or namespaces.

| Ingestion source | Responsibility |
| --- | --- |
| [Shared ingestion](../../../script/rag_initialization/role/all/ingest.py) | Shared PDF catalog and document chunks |
| [Seller ingestion](../../../script/rag_initialization/role/seller/ingest.py) and [helper](../../../script/rag_initialization/role/seller/_utility.py) | Synthetic seller public/private document ingestion and activation |
| [Customer asset directory](../../../script/rag_initialization/role/customer/) | Text asset only; no customer loader is implemented there |

Document retrieval gives customers public content and sellers public content plus their own private corpus. It verifies active catalog records before returning chunks. No customer-private retrieval branch is implemented. Ingestion writes to configured stores and can call embedding services; it is not a passive verification command. Read [development limitations](development_and_validation.md) before attempting it.

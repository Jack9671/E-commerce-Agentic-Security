# Data and security

**Table of Contents**

- 1. Schema and initialization sources
- 2. Refund actions and transaction boundaries
- 3. Reader identity and database security
- 4. Agent persistence and document ingestion

## 1. Schema and initialization sources

Read the [backend map](../AGENTS.md) first. The authoritative checked-in business schema is [`create_tables.sql`](../../../script/postgresql_initialization/create_schema_and_data/create_public_schema/create_tables.sql). It defines accounts, customers/sellers, stores/items/orders, complaint subtypes, and refund transactions. Quote the table name `"order"` in SQL. Complaint status values are `pending`, `approved`, `rejected`, and `error`, with default `pending`.

The current public schema includes `customer_address`, required order receiver name/phone/address, optional `delivered_at`, item `image_url`, and unique refund-transaction links to complaint and order. The packaged [`create_table.sql`](../../agent/src/agent/_internal/resources/create_table.sql) must remain byte-identical to the canonical table SQL. The synchronized seed now selects customer 26 / seller 205 / store 5 / order 2 for the local demonstration. File synchronization does not migrate existing databases; the local setup helper rejects the older retained schema rather than resetting data automatically.

Both packages' `validate_business_schema` inspect refund uniqueness through `pg_index`, rather than requiring initialization-script index names. Each refund link needs a valid, ready, live, immediate, nonpartial unique index with exactly that column as its key; included payload columns are allowed. Renamed constraints are equivalent, while nonunique, composite, expression, deferred, or unrelated indexes do not satisfy the safeguard. This preflight remains read-only and does not migrate existing databases.

[`insert_synthetic_data.sql`](../../../script/postgresql_initialization/create_schema_and_data/create_public_schema/insert_synthetic_data.sql) provides business fixtures. [`delete_tables.sql`](../../../script/postgresql_initialization/create_schema_and_data/create_public_schema/delete_tables.sql) removes business tables/types; it is not a data-preserving security reset.

The seed's `default_<account_id>` values are plaintext placeholders. [Explicit credential preparation](../helpers/synthetic_logins.py) replaces only matching canonical customer/seller placeholders with real Argon2 hashes, retaining existing valid hashes and business records. Fresh local setup prepares every seed account without changing canonical emails. Existing databases require a deliberately selected profile and `--apply`; ordinary login has no plaintext fallback. See the [local guide](../../local_deployment_guide.md) for synthetic login examples.

The [agent-data schema](../../../script/postgresql_initialization/create_schema_and_data/create_agent_data_schema/create_agent_data_schema.sql) prepares an isolated namespace. [Action-budget tables](../../../script/postgresql_initialization/create_schema_and_data/create_agent_data_schema/create_agent_action_budget_tables.sql) hold token windows and run leases. Schema source is not proof that any configured database has been initialized.

## 2. Refund actions and transaction boundaries

| Action | Source behavior |
| --- | --- |
| [Customer request tool](../../agent/src/agent/_internal/skills/customer/submit-refund-complaint/tools.py) | Uses trusted context account ID; inserts a pending refund complaint and linked full-order amount, then marks the order `delivered_complaint` |
| [Seller approval tool](../../agent/src/agent/_internal/skills/seller/resolve-refund-complaint/tools.py) | Uses the agent-owned review adapter to finalize approval, insert the refund transaction, and credit the full saved amount atomically |
| [Business-policy middleware](../../agent/src/agent/_internal/custom_middlewares/business_policy_enforcement/business_policy_enforcement.py) | `POL-RF-001`: customer owns order, no pending/approved refund exists, and order is `delivered` or `delivered_complaint`. `POL-RF-002`: seller owns complaint through its store and complaint is pending. Both readable descriptions are class constants; service `policy_id` expands only agent errors. |

Example: changing who may request a refund requires inspecting both the customer tool and its middleware rule, not only the tool description.

The [traditional refund adapter](../../fastapi/src/traditional_services/refunds.py) and [agent refund adapter](../../agent/src/agent_services/refunds.py) independently enforce the shared schema contract. Each owns its policy checks and writes through its own connection pool; neither imports the other team. Protected requests lock the order before checking for an active refund; approvals lock the complaint/order and update status and wallet together. Exceptions roll back all writes. Seller ownership joins `order.store_id` to `seller.store_id`; the order schema has no `seller_id`. The business middleware adapts service failures and decision artifacts after review, rather than checking in a separate transaction. Protected form routes always enforce these rules; the comparison graph binds its service bypass mode at tool construction.

The [traditional complaint service](../../fastapi/src/traditional_services/complaints.py) and [agent complaint service](../../agent/src/agent_services/complaints.py) retain matching transactional behavior. [Cross-team race and rollback checks](../tests/integration/test_package_transactions.py) protect this shared-schema contract. Protected approval locks order, complaint, subtype, and wallet, requires the full stored order amount, inserts one `refund_transaction`, and credits the wallet in the same transaction. Unique complaint/order links and locked status rechecks reject repeats. Incomplete historical records return a conflict; they are not repaired automatically. The deployed graph always constructs policy-enforcing tools. Legacy trusted-local test adapters can still exercise bypass branches, but no native agent registration or form exposes them.

The [order service](../../fastapi/src/traditional_services/orders.py) locks requested items in identifier order, reserves stock for a pending order, snapshots prices, and adds 30000.00 shipping without debiting the wallet. Payment locks order then wallet and debits only the saved total. Cancellation locks the same order, returns stock once, and credits the full total only when it was paid. Wallet rows use `FOR NO KEY UPDATE` to serialize financial changes without conflicting with unrelated foreign-key checks. New registrations receive 10000000.00; existing balances are never backfilled. Address writes serialize on the owning customer and retain the explicit unset-current-default rule. These operations have real disposable PostgreSQL concurrency and rollback coverage in [test_commerce.py](../tests/integration/test_commerce.py).

Business eligibility applies only to refunds. Delivery and other complaints accept any owned order status and existing complaint history; submission still creates the subtype and changes the order to `delivered_complaint`. Their owning seller may approve or reject from any complaint status, including repeated reviews, without an order-status precondition or financial effects. Authentication, roles, ownership, relationship consistency, and input validation remain mandatory. The explicitly selected three-condition refund policy adds no payment-proof requirement: a non-refund complaint on an unpaid order can make it eligible for a seller-approved refund. This is recorded behavior, not an automatic data repair or payment backfill.

## 3. Reader identity and database security

[`SearchDatabaseTool`](../../agent/src/agent/_internal/custom_middlewares/search_toolkit/tools.py) binds its access mode at construction. Secure queries use separate customer/seller reader credentials and trusted runtime account/role. The backend signs an expiring account claim with a hash-based message authentication code (HMAC); the claim is transaction-local and bound to the database login. The SQL verifier uses `session_user` and returns no identity for missing, malformed, expired, or invalid claims.

Read these scripts in their numbered order when changing database security:

- [001: Reader roles and grants](../../../script/postgresql_initialization/enforce_security/001_create_reader_roles_and_grants.sql).
- [002: Identity infrastructure](../../../script/postgresql_initialization/enforce_security/002_create_identity_auth_infrastructure.sql).
- [003: Verified identity function](../../../script/postgresql_initialization/enforce_security/003_create_verified_account_identity_function.sql).
- [004: Row-level security policies](../../../script/postgresql_initialization/enforce_security/004_enable_row_level_security_policies.sql).

Row-level security (RLS) depends on both grants and policies. Recheck the actual schema, role properties, signing-key configuration, and policies before database changes. Script 003 currently contains a fixed signing-key seed; do not copy its value into memory or treat it as verified live configuration. The [security reset](../../../script/postgresql_initialization/enforce_security/delete_security.sql) is separate from deleting business tables.

Reader grants include the new order receiver/delivery columns and item image URL. Saved addresses are readable only by the owning customer through `customer_read_addresses`; sellers obtain delivery details through their visible orders, without access to the saved-address book. Security reset includes all 13 business tables.

Secure database search uses read-only transactions, timeouts, prepared execution, and a 100-row response limit. Nonsecure search uses the backend login in a read-only transaction and returns all fetched rows. These describe source behavior, not proof that model-generated SQL is safe in an arbitrary deployment.

## 4. Agent persistence and document ingestion

The [budget implementation](../../agent/src/agent/_internal/custom_middlewares/agent_action_budget/) uses `agent_data.agent_token_windows` and `agent_data.agent_run_leases`. Current source defaults are ten model calls and ten tool calls per invocation, 100,000 account tokens per 300-second window, and two account/ten global active runs. Recheck constants before changing policy. Keep account windows, invocation counters, and concurrency separate; do not describe them as one quota.

[`LongTermMemoryMiddleware`](../../agent/src/agent/_internal/custom_middlewares/long_term_memory/long_term_memory.py) schedules account/thread reflections through LangMem's `ReflectionExecutor`, delayed by 60 seconds and replacing pending work for that thread. It uses account-scoped `agent_memory`, `agent_memory_controls`, and derived `agent_memory_search` namespaces. Secure reflection redacts personal data; nonsecure reflection does not. Accepted reflection runs independently of browser sessions. The custom app lifespan drains the executor before closing stores; pending reflection is still best-effort on abrupt worker loss. Runtime memory reset is scoped to these memory roots. This persistence is separate from repository onboarding notes and uploaded documents.

The [search toolkit](../../agent/src/agent/_internal/custom_middlewares/search_toolkit/tools.py), runtime-memory module, and ingestion modules configure PostgreSQL stores and embeddings. They use `AGENT_DATA_DB` when configured, otherwise `POSTGRES_DB`, with an agent-data schema search path to avoid collision with business `public.store`. Check all producers and consumers together before changing embedding dimensions, fields, or namespaces.

| Ingestion source | Responsibility |
| --- | --- |
| [Shared ingestion](../../../script/rag_initialization/role/all/ingest.py) | Shared PDF catalog and document chunks |
| [Seller ingestion](../../../script/rag_initialization/role/seller/ingest.py) and [helper](../../../script/rag_initialization/role/seller/_utility.py) | Synthetic seller public/private document ingestion and activation |
| [Customer asset directory](../../../script/rag_initialization/role/customer/) | Text asset only; no customer loader is implemented there |

Document retrieval gives customers public content and sellers public content plus their own private corpus. It verifies active catalog records before returning chunks. No customer-private retrieval branch is implemented. Ingestion writes to configured stores and can call embedding services; it is not a passive verification command. Read [development limitations](development_and_validation.md) before attempting it.

Seller HTTP upload/list/delete uses [services/documents.py](../../agent/src/agent_services/documents.py); the seller seed helper delegates to that packaged service. File metadata never contains extracted text in management responses. Indexing keeps the catalog unavailable until complete, reuses identical uploads, and serializes activation with deletion. Limits and supported formats are documented in the [API note](agent_server.md). The existing retrieval cutoff is unchanged; an unrelated public result is not evidence that private retrieval succeeded.

Memory is shared across an account's conversations and both modes. Whole-type clear synchronizes with reflection using the account lock and a persistent generation under `agent_memory_controls`; it clears the canonical entries and matching derived index together. Older queued/accepted generations are discarded. Later turns may relearn from saved conversation history. These operation locks remain local to the configured single worker. Shared store construction and migration are separately serialized by [store_setup.py](../../agent/src/agent_services/store_setup.py), including a PostgreSQL advisory lock; do not mistake migration serialization for multi-replica memory/document synchronization.

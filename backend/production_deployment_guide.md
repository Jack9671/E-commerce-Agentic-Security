# Deploy the LangHost backend to Render free services

**Table of Contents**

- [1. Understand the Render deployment](#1-understand-the-render-deployment)
- [2. Prepare Supabase using the repository scripts](#2-prepare-supabase-using-the-repository-scripts)
- [3. Prepare the deployment configuration](#3-prepare-the-deployment-configuration)
- [4. Create free Render Key Value](#4-create-free-render-key-value)
- [5. Deploy the free Render backend](#5-deploy-the-free-render-backend)
- [6. Test the public deployment](#6-test-the-public-deployment)
- [7. Understand sleep, restarts, and memory work](#7-understand-sleep-restarts-and-memory-work)
- [8. Update, recover, and control costs](#8-update-recover-and-control-costs)

## 1. Understand the Render deployment

The filename says production deployment because this is the public deployment path. **The free configuration is a demonstration with interruptions, not continuously available production hosting.** Render explicitly advises against using free instances for production applications. You are still responsible for authentication, database access, migrations, and application behavior.

```mermaid
%%{init: {'theme': 'default'}}%%
flowchart LR
    Client[Browser or Python client] --> Backend[Render free web service<br/>LangHost and application code]
    Backend --> Business[(Existing Supabase project<br/>Business data and extracted memory)]
    Backend --> Conversation[(Separate Supabase project<br/>Conversations and checkpoints)]
    Backend --> Redis[Render free Key Value<br/>Redis-compatible coordination]
    Backend --> Models[DeepSeek and OpenAI providers]
```

The backend runs on Render after your laptop is off. Your laptop's `127.0.0.1` address is not its public address. Render assigns a public address such as `https://YOUR-SERVICE.onrender.com`. Documentation routes retain their paths at that address.

| Service | What the free demonstration means |
| --- | --- |
| Render backend | Sleeps after 15 minutes without inbound traffic; waking usually takes about one minute. Local files are temporary. |
| Render Key Value | Redis-compatible coordination; its contents disappear on restart. |
| Supabase | Persistent PostgreSQL subject to your account's own storage, connection, project, and availability limits. |
| Model providers | Separate usage charges; free Render hosting does not pay for model or embedding calls. |

Render free services also have workspace usage limits and restrictions on high outbound traffic. Database and provider calls consume outbound traffic. Do not create artificial traffic to prevent sleeping. We use Supabase rather than free Render PostgreSQL, so Render's 30-day free database expiry does not apply to these Supabase databases. [Render free-service limits](https://render.com/docs/free)

The example remains Demo Customer, Demo Seller, and one designated order. The public deployment uses separately provisioned test accounts and a test order. Never copy local public demo passwords into real accounts.

**Before chapter 2**

- [ ] I understand that free hosting does not mean every dependency is free or always available.
- [ ] I can identify where business data, conversations, and Redis coordination live.

## 2. Prepare Supabase using the repository scripts

Use two Supabase projects. Your existing project holds business data and application memory. A second project holds only LangHost conversation tables. Both projects contain PostgreSQL, but their tables have different responsibilities.

The application already has `public.store` for sellers' stores. LangHost also needs a `store` table for its default key-value store. **Do not point `DATABASE_URI` at the existing business project.** A separate project avoids this naming conflict without modifying LangHost internals.

Your existing `backend/.env` contains business connection settings. Treat it as private input. No setup or test in the local guide requires modifying that Supabase project. First inspect the existing project's SQL Editor with these read-only queries:

```sql
SELECT to_regclass('public.account'), to_regclass('public.store'), to_regclass('public.order'), to_regclass('public.complaint'), to_regclass('public.customer_address'); -- Check business tables and saved addresses without reading account rows.
SELECT table_name, column_name, is_nullable FROM information_schema.columns WHERE table_schema='public' AND ((table_name='order' AND column_name IN ('receiver_name','receiver_phone','delivery_address','delivered_at')) OR (table_name='item' AND column_name='image_url')); -- Check the current public-schema columns before deploying updated code.
SELECT to_regclass('agent_data.agent_token_windows'), to_regclass('agent_data.agent_run_leases'); -- Check persistent budget tables.
SELECT rolname, rolcanlogin, rolbypassrls FROM pg_roles WHERE rolname IN ('agent_customer_reader','agent_seller_reader'); -- Check the two reader logins.
SELECT schemaname, tablename, policyname FROM pg_policies WHERE schemaname='public'; -- Inspect row-level security policy presence.
SELECT extname FROM pg_extension WHERE extname IN ('pgcrypto','vector'); -- Check required extensions.
SELECT format_type(atttypid,atttypmod) FROM pg_attribute WHERE attrelid=to_regclass('agent_data.store_vectors') AND attname='embedding'; -- Existing memory vectors must use vector(3072).
```

Row-level security (RLS) limits database rows by trusted identity. These queries check prerequisites, not complete security correctness. Run the local regression suite first. Do not display the contents of the identity-secret table.

| Canonical script group under `script/postgresql_initialization` | Use |
| --- | --- |
| `create_schema_and_data/create_public_schema/create_tables.sql` | Initial business tables on an explicitly new, empty business project only |
| `create_schema_and_data/create_public_schema/insert_synthetic_data.sql` | Local synthetic demonstrations; never run automatically on the existing Supabase project |
| `enforce_security/001` through `004` | Reader roles, grants, trusted identity functions, and RLS policies |
| `create_schema_and_data/create_agent_data_schema` | Application memory namespace and action-budget tables |

If prerequisites are missing, stop and prepare a reviewed database change with a backup. The numbered scripts contain initial password/signing-key seed values: do not use those as deployed credentials or rerun role creation blindly. Set private reader passwords and make `APP_RLS_SIGNING_KEY` match the database's private identity key. Keep the JWT signing key separate. Never run `delete_tables.sql`, `delete_security.sql`, or the local seed/reset helper against Supabase.

If this is an intentionally synthetic demonstration project already containing the canonical accounts, their emails are `customer<account_id>@market-demo.local` and `seller<account_id>@market-demo.local`. The backend accepts these existing identifiers for login, while registration retains ordinary email validation. Their public `default_<account_id>` seed values must be converted to Argon2 hashes before login. With explicit permission to prepare that demonstration project's credentials, inspect first and then apply:

```powershell
& backend/.venv-langhost/Scripts/python.exe backend/agent_workspace/helpers/synthetic_logins.py --env-file backend/.env # Inspect only the selected Supabase business profile.
& backend/.venv-langhost/Scripts/python.exe backend/agent_workspace/helpers/synthetic_logins.py --env-file backend/.env --apply # Upgrade exact synthetic placeholders; preserve existing hashes and business records.
```

This is credential preparation, not schema initialization or synthetic seeding. It does not change real registrations, wallets, orders, or conversation storage. Use private passwords for real accounts; public seed passwords belong only to a deliberate demonstration dataset.

Create a new Supabase project for conversations in a nearby region, subject to your account's available project quota. In its connection settings, obtain the **session pooler** connection with port `5432`. The session pooler supports persistent sessions and prepared statements, which the existing application uses. Transaction pooling on port `6543` is not the default path here. Supabase recommends session pooling for persistent backends on IPv4-only networks. [Supabase connection methods](https://supabase.com/docs/guides/database/connecting-to-postgres)

The conversation connection has the form `postgresql+asyncpg://USER:ENCODED_PASSWORD@POOLER_HOST:5432/postgres?sslmode=require`. Use the second project's full pooler username, not the first project's username. Percent-encode special characters in URI credentials; do not encode a password used as a separate `POSTGRES_PASSWORD` value. Keep Transport Layer Security enabled with `sslmode=require`.

The conversation project does not need the business schema or synthetic seed. LangHost migrations create its own tables. Review database exposure and deny anonymous browser access to its server-owned tables. Clients access conversations through the authenticated backend, not through Supabase's public data API.

**Before chapter 3**

- [ ] Existing business data is preserved and missing prerequisites have been resolved deliberately.
- [ ] Conversation storage points to a separate Supabase project.
- [ ] Both connection sets use session pooling and encrypted connections.

## 3. Prepare the deployment configuration

Complete the local guide and its container check first. The repository's `render.yaml` defines the free services. The backend Docker image installs the constrained packages, runs as a non-root user, and starts `python serve.py`. It binds to `0.0.0.0`, honors `PORT`, and starts one worker without reload. [Render web-service port requirements](https://render.com/docs/web-services)

The image also installs the public [Supabase root certificate](certs/README.md) into its system trust store. The pinned conversation runtime verifies the pooler's certificate chain; without this certificate, startup can fail with `CERTIFICATE_VERIFY_FAILED` even when the business connection succeeds. Preserve verification and update the trusted certificate deliberately rather than disabling TLS.

Prepare this private setting list. Values belong in Render environment settings, not in the Blueprint or Git:

| Setting | Source and purpose |
| --- | --- |
| `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Existing Supabase business project; use its full session-pooler username |
| `POSTGRES_CUSTOMER_READER_USER`, `POSTGRES_CUSTOMER_READER_PASSWORD` | Existing business project's customer reader role |
| `POSTGRES_SELLER_READER_USER`, `POSTGRES_SELLER_READER_PASSWORD` | Existing business project's seller reader role |
| `APP_RLS_SIGNING_KEY` | Existing private database identity key; do not substitute the JWT key |
| `DATABASE_URI` | Second Supabase project's conversation connection |
| `REDIS_URI` | Render Key Value internal connection; Blueprint supplies it |
| `CORS_CONFIG` | JSON object with an exact `allow_origins` list for the approved Vercel frontend and any explicitly approved preview/local origins |
| `APP_JWT_SECRET` | Blueprint generates a separate random value; preserve it across normal deployments |
| `APP_ACCESS_TOKEN_MINUTES` | `60` by default; token lifetime does not control accepted background work |
| `DEEPSEEK_API_KEY`, `OPENAI_API_KEY` | Existing provider credentials, supplied privately |
| `PGSSLMODE` | `require` for business PostgreSQL |
| `LG_RUNTIME_PG_AUTO_MIGRATE` | `false`; run conversation Alembic migrations deliberately first |
| `PG_POOL_SIZE`, `PG_MAX_OVERFLOW`, `N_JOBS_PER_WORKER` | `5`, `0`, and `1` initially; LangHost also owns separate checkpoint/store pools |

`AGENT_DATA_DB` is omitted so application memory uses the business database's `agent_data` schema. Tracing is off initially. Turning on LangSmith tracing later requires its own credentials and a decision about recorded data and usage costs.

Free Render web services do not provide the paid pre-deploy-command or shell workflow. Run the conversation migration from your computer. Keep cloud settings together in the ignored `backend/.env`: existing `POSTGRES_*` settings point to the business project, and `DATABASE_URI` points to the separate conversation project. Keep `.env.local` for disposable Docker settings. On Render, supply the cloud values through the service's Environment settings; the private files are excluded from the image. Do not paste connection strings into command lines or commit this file.

```powershell
Push-Location backend # Resolve the application module and operator file.
& ./.venv-langhost/Scripts/python.exe serve.py --env-file .env --migrate # Read cloud settings and migrate only the separate conversation project selected by DATABASE_URI.
Pop-Location # Return after migration completes successfully.
```

Run this only after confirming the URI targets the empty conversation project. This command performs remote schema writes when you execute it; writing this guide does not execute it. A failed migration must be resolved before deployment. The runtime still performs idempotent checkpoint/store table setup at startup; disabling automatic Alembic migrations does not disable all startup schema setup. Its database login therefore needs the required table-creation permissions in that isolated project.

For an operator shell with an inherited `DATABASE_URI`, process settings take precedence over the file. Start a clean shell or remove that inherited variable before the migration. Never assume the filename alone overrides process settings.

The frontend is a separate Vercel Vite project. Set its Root Directory to `frontend`, Install Command to `npm ci`, Build Command to `npm run build`, and Output Directory to `dist`. Set `VITE_API_BASE_URL` to the public HTTPS Render backend origin, without `/api`. This is a public browser setting; all database, signing, and provider credentials remain on Render. The [frontend workflow](../frontend/README.md#4-prepare-vercel-and-render) contains the complete dashboard settings and direct-route checks. [Vercel Vite guidance](https://vercel.com/docs/frameworks/frontend/vite)

In Render, use a `CORS_CONFIG` value such as `{"allow_origins":["https://YOUR-FRONTEND.vercel.app"]}`. Add approved preview origins individually; do not allow every Vercel project. LangHost's server-wide middleware handles methods and bearer/JSON headers. Restart or redeploy the backend after changing the policy. Redeploy the frontend after changing `VITE_API_BASE_URL`, because Vite embeds it at build time. [Vite environment variables](https://vite.dev/guide/env-and-mode.html)

**Before chapter 4**

- [ ] I have privately prepared both projects' distinct connection settings.
- [ ] Conversation migrations succeeded against the intended second project.
- [ ] The local container passed, and I know its measured resource use and limits.

## 4. Create free Render Key Value

Use the Blueprint as the main path: it creates `project-a-langhost-redis` and the backend together. Do not also create a duplicate service manually. Both services default to Singapore; adjust both regions together before creation if another region is closer to your Supabase projects and users.

Review these fields in the creation screen or the resulting service settings:

- Service type: **Key Value**.
- Plan: **Free**.
- Region: the same as the backend.
- Memory policy: **noeviction**.
- External network access: disabled; the Blueprint uses an empty external allowlist.

`noeviction` means the service returns a write error when full instead of deleting arbitrary existing keys. It does not add disk persistence. Render Key Value is Redis-compatible and currently uses Valkey for new instances. The backend receives the internal connection string through the Blueprint's `fromService` reference. You do not install Redis on your laptop for this deployed service. [Render Key Value documentation](https://render.com/docs/key-value)

If adding Key Value manually to an existing deployment instead, copy its internal connection string privately into the backend's `REDIS_URI`. Do not expose Redis publicly to make the backend connect; same-region Render services can use the internal connection.

**Before chapter 5**

- [ ] The planned Key Value service is Free, same-region, and uses `noeviction`.
- [ ] I understand a Key Value restart loses free-tier coordination data.

## 5. Deploy the free Render backend

The repository must be available through your connected Git provider before Render can build it. Review and publish the intended revision through your normal Git process; this guide does not push it automatically.

1. Sign in to Render and choose **New → Blueprint**.
2. Connect the intended repository and branch. Select the repository-root `render.yaml`.
3. Review the two services. Both must show the **Free** plan. Do not add a Render PostgreSQL database: this path uses Supabase.
4. Enter the requested secret environment values from chapter 3. Check that business credentials belong to the first project and `DATABASE_URI` belongs to the second.
5. Create the Blueprint. Inspect the backend build log, then its startup log.
6. Confirm the health check path is `/api/health` and the service becomes healthy.
7. Open `https://YOUR-SERVICE.onrender.com/api/health`; expect `{"status":"healthy"}`.
8. Open `/docs` for Agent Server documentation and `/api/docs` for the custom FastAPI documentation.

The Blueprint uses `backend/Dockerfile` with `backend` as its Docker context. It installs the agent and traditional team packages and copies shared startup files into one LangHost service. Its start command comes from the Docker image. It does not run `langgraph dev`, Docker Compose, or a second Redis process inside the backend container. Automatic deployment is off initially so a repository push does not silently deploy a new revision.

Startup can fail if the conversation migrations were skipped, a connection points to the wrong project, passwords were encoded incorrectly, the signing key is missing, or dependencies exceed available memory. Inspect safe error categories. Never paste environment values or token-bearing requests into a public issue. Health indicates the process started; the next chapter verifies behavior.

**Before chapter 6**

- [ ] Both service plans are Free and backend health succeeds at its public address.
- [ ] Startup logs show the PostgreSQL runtime, with no secrets exposed.
- [ ] I have recorded the deployed revision rather than assuming a local build equals a cloud deployment.

Set `GEOAPIFY_API_KEY` in the backend service's Render **Environment** settings to enable readable addresses. The Blueprint declares it as `sync: false`; supply the actual key privately. Local `.env` files are excluded from the Docker image and are not uploaded automatically. Geoapify lookup remains optional: missing configuration produces a safe coordinates-only fallback. Do not expose this key through frontend `VITE_` variables.

## 6. Test the public deployment

Use separately designated test accounts and an order in the business database. The local guide's customer `26` and order `2` are examples from the disposable seed; they are not permission to mutate those identifiers remotely. Do not seed the existing Supabase database to make the numbers match.

In the Vercel frontend or `/api/docs`, register a designated test customer and seller with private passwords and unique emails. Use the role-specific `/api/auth/customer/register` and `/api/auth/seller/register` endpoints when testing documentation. Registration returns the token and full profile; a new customer receives 10000000.00 VND, while existing balances remain unchanged. In the seller session, create a test item priced at 100000.00 with positive stock. In the customer session, add an address and create a pending order through checkout or POST /api/orders. The total must be 130000.00 including shipping. Pay from the customer wallet; expect 9870000.00. The seller then ships and delivers, after which the customer submits a refund complaint and the seller approves it. Expect one refund transaction and 10000000.00 remaining. These writes use intentionally created test records; never seed the existing project to match local identifiers.

Log in through `/api/auth/login`. Use the returned application access token in Swagger's **Authorize** control or in an `Authorization: Bearer <access_token>` header. A Supabase API key or Supabase Auth token is not this backend's login token.

Perform these checks with the designated records:

| Check | Expected result |
| --- | --- |
| Health and login | Public health succeeds; valid account login returns a token |
| Both assistants | Authenticated assistant search returns both registered graph identifiers |
| Secure chat and comparison chat | Each completes a small Hello turn; memory and refund review are always enabled |
| Account isolation | A second account cannot read, modify, resume, or cancel the first account's conversation |
| Customer form | Customer submits the test order; response is `201` with a pending complaint and decimal-string amount |
| Seller form | Owning seller approves that complaint; response is `200` with the new wallet balance |
| Duplicate approval | Returns `409`, with no second wallet credit |
| Invalid identity fields | Extra account/role/security fields are rejected with `422` |
| Missing token or wrong role | `401` or `403`, respectively |
| Wallet lifecycle | Creation leaves balance unchanged; payment debits the saved total; paid cancellation and approved refund return it once |
| Insufficient funds | `409 insufficient_wallet_balance`; wallet unchanged and order stays pending |
| Vercel direct route refresh | `/orders`, `/complaints`, and `/seller` load the application through the SPA rewrite |
| Browser CORS | Approved exact origin can read normal/error responses; unrelated preview origins fail preflight |
| Optimaval history and review | Owned direct conversation URLs restore history; both modes require refund review and reject stale decisions |
| Memory management | Exactly three types; a whole-type clear preserves the other two and invalidates older reflection |
| Seller documents | Owned metadata lists, public/private retrieval, bounded uploads, and selected deletion work without original-file downloads |
| Themes and mobile | Light/dark persists across refresh; history and diagnostics drawers close with Escape |

Reuse the local guide's PowerShell request patterns, replacing the base address, accounts, passwords, and order identifier with these private deployment test values. Keep tokens in variables rather than displaying them. Standard graph routes include `POST /assistants/search`, `POST /threads`, and `POST /threads/<thread_id>/runs/stream`. For review tests, use the same owner and per-call approve/edit/reject command shapes taught locally.

Both graph variants remain available to authenticated users as required. The comparison graph intentionally disables controls. Demonstrate it only against designated test records; this deployment does not add a new restriction around that variant.

Save one thread identifier, restart the Render backend deliberately, log in again, and retrieve the thread. It should remain in the conversation project. Verify live provider access and extracted memory separately from deterministic local tests. Record failed checks accurately; a healthy service alone is not acceptance.

**Before chapter 7**

- [ ] Authentication, the protected agent, ownership, and the designated form flow have actual results recorded.
- [ ] I did not apply local seed/reset scripts to the existing Supabase project.
- [ ] A saved owner conversation remains available after a backend restart.
- [ ] The Vercel frontend passes the wallet example and direct-route refresh with its deployed backend origin.

## 7. Understand sleep, restarts, and memory work

If Demo Customer returns after an idle period, the first request may wait while Render wakes the backend. Persisted conversation data remains in Supabase while the backend sleeps. A new process still needs working database credentials and providers to continue serving requests.

An active stream can fail during a deploy, backend restart, or Redis interruption. Reconnect, authenticate, and inspect the saved run/thread state. Do not blindly repeat a database-changing request after a network timeout: it might already have committed. Protected duplicate refund rules remain the final write safeguard.

The application schedules reflection after a completed turn, with a 60-second delay. Closing the browser or discarding the token does not itself cancel accepted work. Keeping the backend alive allows it to finish. Graceful shutdown attempts to drain reflection before closing stores, but Render's shutdown window and abrupt restarts can still interrupt it. This task does not add a persistent reflection queue.

For a manual live check, tell the agent “I prefer Vietnamese,” complete the turn, close the client, and wait while the backend remains running. Memory is always enabled. Open Optimaval's memory subpage as that account and inspect the later update. Clearing one type invalidates older reflection but permits later turns to learn again from saved history. Record actual completion. Conversation persistence alone does not prove reflection finished.

Do not store durable files on the free backend filesystem. Use PostgreSQL for the existing durable application records. Monitor actual memory during imports, a chat run, and reflection; one idle measurement is insufficient. If the process is terminated for exceeding the free plan's memory, the free plan has not passed acceptance for this workload.

Uploaded document metadata and searchable text persist in the business project's existing application store. Original bytes are transient and no download endpoint is added. Preserve the configured one worker: account reflection/clear locks and per-document processing/deletion locks remain process-local. A Redis restart does not delete PostgreSQL text or conversation history, but interrupted streams and incomplete processing still need inspection. After a lost stream use Recover status or native run/state reads; do not repeat an uncertain upload, message, or review decision automatically. Exact-origin CORS must include `Last-Event-ID` and the SDK header; the server supplies these defaults.

**Before chapter 8**

- [ ] I can distinguish cold-start delay, a broken stream, and lost pending reflection.
- [ ] I have measured a representative workload before calling the free plan sufficient.

## 8. Update, recover, and control costs

Keep automatic deploys off until the workflow is familiar. For each update: run the local tests and image check, review dependency/schema changes, back up the affected database, apply any reviewed conversation migrations, then use Render's manual deployment for the intended revision. Verify login, the registered graph, and a saved thread afterward.

The conversation migration command in chapter 3 is an explicit operator operation. Never run business seed or drop scripts as a release command. A code rollback does not undo database migrations or wallet transactions. Avoid automatically downgrading schemas during recovery; first assess whether the previous code can read the current schema.

Use your Supabase plan's supported backup/export and restore procedure for **both** projects. A persistent database is not a backup. Keep database exports outside Git, encrypted where appropriate, and verify restoration into a separate target. Do not restore over the real business database while practicing.

Review Render usage limits, Supabase storage/connections/project limits, model-provider usage, and optional tracing charges independently. Free-plan availability and prices can change; check the linked official documentation before deploying. No paid service is selected automatically by this Blueprint.

Remove an unused deployment by deleting its Render services deliberately. Deleting the Render backend does not automatically delete the separate Supabase projects. Keep or remove those databases only after deciding whether their data must be retained. Do not delete the existing business project as a cleanup shortcut.

Move beyond this free demonstration when users need continuous availability, larger memory, reliable background processing, or stronger recovery guarantees. Paid hosting alone does not make the current reflection queue durable; that requires an application change.

**Completion checklist**

- [ ] I know how to deploy a selected revision and what a code rollback cannot undo.
- [ ] Both databases have an appropriate backup/recovery procedure.
- [ ] I have recorded cloud checks separately from the local verification record in [TESTING.md](agent_workspace/TESTING.md).
- [ ] I understand the conditions that make the free demonstration unsuitable for my intended users.

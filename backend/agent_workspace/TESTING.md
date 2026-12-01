# Backend testing guide

**Table of Contents**

- 1. Placement
- 2. Reuse and execution
- 3. LangHost and deployment verification
- 4. Traditional frontend integration checks
- 5. Optimaval verification

## 1. Placement

Follow the [root rules](../../AGENTS.md) and [backend map](AGENTS.md). All future agent-written backend and script testing code belongs here, including permanent regression tests and exploratory check scripts. Do not put new tests in `backend/tests` or production middleware folders.

| Workspace-relative path | Contents |
| --- | --- |
| `tests/unit` | Isolated logic and regression tests |
| `tests/integration` | Multi-component, disposable-database, or external-service checks |
| `tests/smoke` | Small import and execution checks |
| `fixtures` | Minimal synthetic inputs and reusable SQL fixtures |
| `helpers` | Shared testing utilities |
| `artifacts` | Disposable logs, reports, outputs, and temporary database files; ignored by Git |

Create a directory when adding useful content; empty scaffolding is unnecessary. Keep tests, fixtures, and helpers visible to Git. Production ingestion commands, seed corpora, and initialization scripts remain under `script`.

Example: save a refund-policy regression as `tests/unit/test_refund_policy.py`, with synthetic inputs in `fixtures` only when reuse justifies a separate file.

## 2. Reuse and execution

- The focused pytest suite is configured by `backend/pyproject.toml`. Install the two team packages and shared test tools using the [package guide](../README.md) before running shared checks. Commands below use the repository root as their working directory.
- Use descriptive test filenames and group by feature as the suite grows. Consolidate reusable checks instead of keeping numbered or dated copies of the same experiment.
- Keep Python code minimal, typed, and readable, with explanatory inline comments. Share a helper only when it removes real duplication.
- Install the owning package for ordinary imports. Shared pytest configuration supplies the backend root and both team source roots; each team has its own workspace and test configuration.
- Keep fixtures synthetic and small. Never save environment values, credentials, production records, or personal data.
- Mark checks that mutate a database or call providers. Keep them separate from default local checks and document required resources and cleanup.
- Use focused checks appropriate to the change and report actual verification limits. Follow [development and validation](memory/development_and_validation.md) for check selection.

Default local checks do not mutate a database or call providers:

```powershell
& backend/.venv-langhost/Scripts/python.exe -m pytest -c backend/pyproject.toml backend/agent_workspace/tests -m 'not integration' -q # Run portable-resource, public-contract, and memory-lifecycle checks.
```

Use the LangHost Docker-backed runner in chapter 3 for the complete suite. It creates fresh business and conversation databases and never selects the application's cloud settings. Pass a path such as `agent_workspace/tests/integration/test_forms.py` for a focused run.

Integration coverage includes real PostgreSQL registration/refund transactions, concurrent operations, rollback, quotas/leases, cancellation, and approve/edit/reject review. The server fixture uses production `serve.py`, real PostgreSQL memory/document stores, and deterministic model/extraction/3072-dimensional embedding adapters. Its actual reflection executor writes canonical memory, vectors, and a disposable completion marker. Closed streams must not prevent accepted work finishing; a lifespan check covers graceful draining.

[Schema prerequisite checks](tests/integration/test_schema_prerequisites.py) exercise both packages against real PostgreSQL indexes: canonical and renamed uniqueness, included columns, missing guards, and unsafe nonunique, partial, composite, expression, deferred, or unrelated alternatives. Run this file with `helpers/run_langhost_checks.py`; the runner creates and removes only uniquely named disposable local databases.

Login compatibility checks cover canonical `market-demo.local` customer/seller identifiers, case normalization, both traditional portals and compatibility login, wrong-role and wrong-password rejection, and continued rejection of plaintext stored seed passwords. Unit checks keep malformed/reserved identifiers and strict registration behavior separate. The focused contract, local configuration, form, canonical-schema, and synthetic-preparation suite passed 64 checks after this change using disposable local databases. [Synthetic preparation tests](tests/integration/test_synthetic_logins.py) cover both roles, inspection without writes, rerun stability, ordinary-account preservation, complete wallet/order preservation, unrecognized credentials, and batch rollback after an injected failure.

A separately authorized preparation of the existing synthetic Supabase and ordinary local datasets verified every canonical account's Argon2 hash against the seed password pattern. Seven customer/seller examples, including both role ranges and the former local demo identities, then passed login and authenticated profile restoration against the running local LangHost server and the FastAPI application configured for Supabase. This establishes synthetic authentication behavior, not a remote deployment, complete Supabase readiness, or live agent execution. Regression runners continue to use unique disposable local databases only.

Package validation builds each root with `python -m build --wheel --no-isolation`, with output under ignored `artifacts/wheels`. Boundary tests import each bootstrap in an isolated Python process with sibling and shared composition imports blocked; the traditional bootstrap also blocks all model/native-server libraries. The Linux image installs the two team packages into its own environment and reads packaged graph resources. The schema resource must match the canonical initialization SQL byte for byte. LangGraph CLI configuration and Dockerfile generation are separate from an actual Docker build.

The optional official development-server workflow requires its own environment and credentials. It is separate from this LangHost suite. Live providers, Supabase configuration, and cloud deployment require independent verification.

## 3. LangHost and deployment verification

LangHost is the primary deployment workflow. Install the independent packages in `backend/.venv-langhost` with `backend/constraints-langhost.txt`, following the [package guide](../README.md). This runtime snapshot includes compatible FastAPI and OpenTelemetry versions; do not install the optional official development-server extra as the LangHost launch method. See the [local guide](../local_deployment_guide.md) for Docker startup and isolated synthetic seeding.

From the repository root:

```powershell
& backend/.venv-langhost/Scripts/python.exe -m pip check # Validate the isolated environment.
& backend/.venv-langhost/Scripts/python.exe -m pytest -c backend/pyproject.toml backend/agent_workspace/tests -m 'not integration' -q # Check configuration isolation, queue serialization, contracts, resources, and memory cleanup.
& backend/.venv-langhost/Scripts/python.exe backend/agent_workspace/helpers/local_deployment.py configure # Generate local settings once.
& backend/.venv-langhost/Scripts/python.exe backend/agent_workspace/helpers/local_deployment.py up # Start and seed only the marked local Docker databases.
& backend/.venv-langhost/Scripts/python.exe backend/agent_workspace/tests/smoke/check_local_stores.py # Check real vector-store migrations without embedding or model requests.
& backend/.venv-langhost/Scripts/python.exe backend/agent_workspace/helpers/run_langhost_checks.py # Run the suite through actual LangHost and disposable test databases.
& backend/.venv-langhost/Scripts/python.exe backend/agent_workspace/helpers/validate_deployment.py # Validate against Render's published schema and check guide navigation.
& backend/.venv-langhost/Scripts/python.exe backend/agent_workspace/helpers/local_deployment.py image # Build the deployment image.
& backend/.venv-langhost/Scripts/python.exe backend/agent_workspace/helpers/local_deployment.py container # Serve the image on loopback port 2025.
& backend/.venv-langhost/Scripts/python.exe backend/agent_workspace/tests/smoke/check_local_forms.py # Consume the seeded demo refund through real HTTP without model calls.
& backend/.venv-langhost/Scripts/python.exe backend/agent_workspace/tests/smoke/check_local_reload.py # Start and reap an owned reload-child health check on a temporary loopback port.
```

The LangHost runner requires an already healthy named local Compose stack. It generates two fresh `project_a_test_*` databases on that loopback PostgreSQL service, uses Redis logical database 15, disables dotenv/tracing/provider calls, then removes only its generated databases. It explicitly blanks `GEOAPIFY_API_KEY` so adding that credential to the private local profile cannot consume geocoding quota during automated checks. The ordinary seeded databases and Supabase remain untouched. Existing transaction/budget tests are reused; the server fixture selects the production `serve.py` entrypoint with workspace-only deterministic model/extraction adapters. It checks both variants, ownership, review/resume, detached reflection, PostgreSQL checkpoints after backend restart, and persistence after restarting the explicitly named local Redis container. Restart coverage is skipped in the official development-server runner.

[`test_public_schema.py`](tests/integration/test_public_schema.py) runs the canonical synthetic seed and repaired table-deletion script, checks identity-sequence safety and full-order refunds, exercises new receiver/image column permissions and saved-address ownership with actual reader identities, and verifies refusal to reuse the older marked local schema. Run it through `run_langhost_checks.py agent_workspace/tests/integration/test_public_schema.py`. These checks use generated databases; they do not upgrade the retained local database or Supabase. The seed currently selects customer 26, seller 205, store 5, order 2. Applying the updated SQL to an existing deployment requires a separate reviewed migration or an explicitly requested disposable reset.

Current verification uses the updated canonical schema and rebuilt image described below. The ordinary local seed and real Supabase projects are not reset by the regression runner.

`check_local_forms.py` deliberately changes the ordinary synthetic demonstration order. Use the explicit local reset/reseed command afterward if the guide should start with a fresh eligible order. It accepts only local ports 2024/2025, keeps access tokens in memory, and never connects directly to a remote database. The schema/navigation validator is read-only and retrieves the public Render schema; `--schema PATH` supports cached offline validation. Schema validation is not an actual Render deploy.

The custom startup bridge must remain under actual-server coverage: skipping lifespan store access, serializing only the verified custom user type, and binding supported public preferences without accepting actor identity. API 0.11.1 omits native factory context; losing the fallback drops requested thinking/timezone preferences. Refund review is now unconditional in both constructions. The Windows loop selection remains necessary for asynchronous Psycopg.

The original traditional integration baseline passed 97 checks. Current Optimaval coverage and provider verification are described in chapter 5. Windows/Linux dependencies pass `pip check`; image checks compile the protected production graph schema, serve native/custom documentation, and complete the 130000.00 wallet/refund flow with one refund transaction. Idle image memory after deterministic requests is about 205–208 MiB; live-provider peak usage inside the image remains unmeasured. The ordinary local databases and Supabase are not reset by regression checks. Live Supabase session-pooler behavior and Render capacity under real workload remain unverified. The bounded deployed image/text checks are recorded in the frontend testing guide; they do not establish load capacity.

## 4. Traditional frontend integration checks

Refund policy regressions live in [test_refund_policies.py](tests/unit/test_refund_policies.py) and [test_complaint_policies.py](tests/integration/test_complaint_policies.py). Run them with the existing forms, commerce, and agent-runtime files through the guarded LangHost runner. Coverage includes the complete complaint/order-status matrix, POL-RF attribution and exact synchronous/asynchronous agent messages, non-refund ownership/validation, repeated nonfinancial review, subtype rollback, refund after earlier complaints, and the explicitly selected unpaid-order refund flow. HTTP errors retain their concise code/message envelope; no internal policy field is serialized. Existing refund race and wallet rollback tests remain required.

Refund semantics remain covered by the complaint, form, commerce, agent-runtime, and cross-team transaction checks. The existing exact customer-policy wording expectation is recorded in chapter 5; the business rule itself is unchanged. Regression databases are generated and disposable; ordinary local business records and Supabase are not reset.

[Commerce integration tests](tests/integration/test_commerce.py) exercise all 32 primary operations plus compatibility routes using the canonical schema. Coverage includes new registration balances, incomplete registration rollback, role/store ownership, strict bodies, addresses/default conflicts, catalog filtering, stock contention, saved price history, insufficient funds, shared-wallet payment races, payment/cancellation races, nonfinancial complaint review, repeated refund approval, legacy/new approval races, and injected write failures. [Contract checks](tests/unit/test_commerce_contracts.py) verify route inventory and public request boundaries.

[Actual-server CORS checks](tests/integration/test_http_cors.py) cover an approved Vercel origin, an unrelated denied origin, preflight, protected-route 401, and sanitized database-failure 503 responses. [Container checks](tests/integration/test_container.py) are skipped unless an explicit built image is selected. They pass secret values through the Docker client's environment by variable name, publish a nondefault port on loopback, use generated test databases, and remove only their uniquely named container.

```powershell
docker build -f backend/Dockerfile -t project-a-langhost:traditional backend # Build the same Linux image used by Render.
$env:PROJECT_A_TEST_IMAGE = 'project-a-langhost:traditional' # Enable the image scenario deliberately.
& backend/.venv-langhost/Scripts/python.exe backend/agent_workspace/helpers/run_langhost_checks.py # Run all backend checks with the image included.
Remove-Item Env:PROJECT_A_TEST_IMAGE # Keep ordinary test runs independent of image availability.
& backend/.venv-langhost/Scripts/python.exe backend/agent_workspace/helpers/run_langhost_checks.py ../frontend/agent_workspace/tests/integration/test_browser.py # Run Playwright through the actual disposable LangHost fixture.
```

See the [frontend testing guide](../../frontend/agent_workspace/TESTING.md) for isolated tests, browser installation on D:, asset-case checks, production builds, and verification limits. No traditional request creates an agent run or calls a model. Do not point any automated write scenario at existing local seed records or cloud data.

The native contract was updated in place to Version 2.1 with revision guards. Readback verified all 468 new/replacement passages as red (`#FF0000`) and preserved unchanged text styling. An exported 86-page PDF was inspected at the revised wallet rules, token schema, district schema, payment schema, and final invariants; all 28 applicable complete response examples validate against the executable Pydantic models. Verification artifacts remain ignored.

## 5. Optimaval verification

Current two-folder coverage has **116 passing integration cases**, **78 passing central unit checks**, and **8 passing team contract checks** across the complete guarded run and focused reload/image checks. The one pre-existing customer-policy wording assertion remains failing: the expected text places `1)` before `the order`, while the unchanged source places it after `the order`. This is not a refund transaction failure. No additional implementation failure remains in the checks above. One upstream deprecation warning remains.

[Package-boundary checks](tests/unit/test_package_boundaries.py) block sibling and root composition imports, restrict shared startup to public team entrypoints, validate standalone/combined native configurations with the pinned parser, require exactly one lifecycle per package, and verify that the team folder does not shadow the FastAPI framework. [Local configuration checks](tests/unit/test_local_deployment.py) exercise Uvicorn's actual file filter so shared/team source changes reload while nested environments, tests, and build outputs do not. [Standalone checks](tests/integration/test_standalone_packages.py) launch traditional-only and agent-only servers and verify their disjoint route inventories. [Shared-schema checks](tests/integration/test_package_transactions.py) race independently owned traditional and agent refund operations, requiring one credit and rollback after either implementation fails. Both team packages build wheels; the traditional wheel imports and registers routes in an isolated environment with no agent or LangHost installed.

The Linux image smoke check compiles the protected production graph schema, serves native/custom documentation, completes the exact wallet/refund flow, rejects duplicate credit, and confirms traditional operations acquire no graph lease. Real-provider peak memory remains unmeasured. Image startup retains its owned container until diagnostics are captured, then removes it in cleanup.

[Unit tests](tests/unit/test_optimaval.py) cover retired flag rejection, actual compiled private reducer channels, queued/running reflection versus whole-type clear, cold store factory serialization, PDF/UTF-8/size limits, duplicate indexing, failed activation, owner isolation, and upload/delete races. [Runtime tests](tests/integration/test_agent_runtime.py) force actual summarization and verify that full display history and separate summary/answer usage survive. Private presentation channels are inspected through checkpoint state, not public graph output.

[Tool-history tests](tests/unit/test_tool_history.py) reproduce immediate tool results followed by native message-ID assignment, normalize older duplicates, preserve final status and distinct tool calls, and retain legacy records. The native review/resume integration scenarios require unique completion records after all four review outcomes; no provider calls are needed.

[Actual-server tests](tests/integration/test_optimaval_server.py) exercise native immutable modes, safe metadata changes, strict user-message input, seven management operations, real PostgreSQL stores, both variants' mandatory reviews, stale decisions, diagnostics, and owner-only cancellation with lease release. Actual-server checks distinguish native stopped status from saved tool approvals, require a deliberate next turn after Stop, and reject deletion while a refund review remains pending. The pinned runtime adds `run_ids`/`status` cancellation metadata; authorization permits those selectors only for the actual interrupt action. Target ownership is checked before native parallel reads to avoid masking a denied request with a shared-session cleanup error. CORS checks include the official client's `Last-Event-ID` and SDK header.

From the repository root, with the named local Docker stack already healthy:

```powershell
docker build -f backend/Dockerfile -t project-a-backend:optimaval backend # Build the final deployment image without private files.
$env:PROJECT_A_TEST_IMAGE = 'project-a-backend:optimaval' # Include the actual Linux image scenario.
& backend/.venv-langhost/Scripts/python.exe backend/agent_workspace/helpers/run_langhost_checks.py # Run all backend checks on unique local databases.
Remove-Item Env:PROJECT_A_TEST_IMAGE # Keep image selection explicit for later runs.
& backend/.venv-langhost/Scripts/python.exe backend/agent_workspace/helpers/run_langhost_checks.py ../frontend/agent_workspace/tests/integration/test_browser.py # Run the real-browser workspace and shopping scenarios.
```

The separately invoked [live helper](helpers/run_live_optimaval.py) reads only DeepSeek/OpenAI provider keys from the private `.env`, while importing all database settings from the guarded local profile. It creates unique business/conversation databases, uploads one small document, runs two short conversations, observes document search and delayed memory, and removes only its own test data/process. A watchdog enforces three minutes; callbacks cap answering plus summary/reflection at twelve model invocations, with test-only retries disabled. Counter/result artifacts contain no credentials or conversation text.

```powershell
& backend/.venv-langhost/Scripts/python.exe backend/agent_workspace/helpers/run_live_optimaval.py # Explicitly invoke the bounded, chargeable provider check after deterministic checks.
```

The bounded local live-provider check completed two conversations, cited the uploaded document, and finished memory reflection using **six model calls**. It does not prove cloud deployment, production database state, all thinking modes, provider-driven refund planning, or peak free-plan memory capacity. Deterministic review/transaction checks remain separate from provider verification. Normal daily local startup still uses `.env.local`; its provider placeholders must be privately replaced as taught in local-guide chapter 3.

The agent-owned [reverse-geocoding unit suite](../agent/agent_workspace/tests/unit/test_geocoding.py) isolates HTTP provider behavior. The combined [Optimaval server checks](tests/integration/test_optimaval_server.py) include authenticated location-route inventory, rejection of caller identity, and safe missing-configuration fallback without provider access. The frontend Settings suite uses synthetic reverse responses and real native full/compact runs; a separate explicit live smoke validates the configured provider independently.

[Image unit checks](tests/unit/test_image_prompts.py) validate formats, forged MIME types, animation, dimensions, malformed data, limits, native serialization, byte-preserving redaction, and reflection filtering without real providers. [Native image integration](tests/integration/test_image_server.py) exercises the protected graph, streaming, saved image bytes, account isolation, follow-ups, validation, and refund review through disposable LangHost storage. Run with the existing guarded `run_langhost_checks.py` helper. [The explicit vision smoke helper](helpers/check_image_provider.py) imports only the private DeepSeek credential and makes one attempt with a synthetic red square; it never selects a business database. Its results must be reported separately from deterministic tests.

The current single-agent release registers only `agent_with_security_control`; older comparison verification records are historical. Native assistant discovery/count filters inactive persisted registrations without deleting runtime data. Cancellation checks wait up to five seconds for the factory's committed lease cleanup after the native terminal stream result, then require a successful deliberate next run. Windows fixture startup is bounded at 120 seconds; model timeouts are unchanged. Run Docker image checks, native integration, and browser integration sequentially on constrained local Docker installations.

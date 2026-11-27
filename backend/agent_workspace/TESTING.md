# Backend testing guide

**Table of Contents**

- 1. Placement
- 2. Reuse and execution

## 1. Placement

Follow the [root rules](../../AGENTS.md) and [backend map](AGENTS.md). All future agent-written backend and script testing code belongs here, including permanent regression tests and exploratory check scripts. Do not put new tests in `backend/src/tests` or production middleware folders.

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

- The focused pytest suite is configured by `backend/src/pyproject.toml`. Install `backend/src[dev]` in the backend virtual environment before running it. Commands below use the repository root as their working directory.
- Use descriptive test filenames and group by feature as the suite grows. Consolidate reusable checks instead of keeping numbered or dated copies of the same experiment.
- Keep Python code minimal, typed, and readable, with explanatory inline comments. Share a helper only when it removes real duplication.
- Put `backend/src` on the module search path when checks import `agent`; keep that setup in the documented command or a shared test helper.
- Keep fixtures synthetic and small. Never save environment values, credentials, production records, or personal data.
- Mark checks that mutate a database or call providers. Keep them separate from default local checks and document required resources and cleanup.
- Use focused checks appropriate to the change and report actual verification limits. Follow [development and validation](memory/development_and_validation.md) for check selection.

Default local checks do not mutate a database or call providers:

```powershell
& backend/.venv/Scripts/python.exe -m pytest -c backend/src/pyproject.toml -m 'not integration' -q # Run portable-resource, public-contract, and memory-lifecycle checks.
```

Run the complete suite against a newly initialized, password-protected loopback PostgreSQL cluster:

```powershell
$env:PYTHONUTF8 = '1' # Let the Windows subprocesses print UTF-8 diagnostics.
& backend/.venv/Scripts/python.exe backend/agent_workspace/helpers/run_database_checks.py # Create an isolated cluster, run tests, stop it, and remove its temporary files.
```

The full suite requires native `initdb` and `pg_ctl` on `PATH`; this workstation provides them under `D:/Tools/PostgreSQL/18/pgsql/bin`. The helper generates ephemeral credentials in child-process environment, disables dotenv and tracing, sets an explicit `project_a_test_*` marker, and permits database writes only on loopback. It never reads the application's `.env` or connects to the configured live database. Its one-time initdb password file is removed immediately after initialization. Cluster files and diagnostic output stay under ignored `artifacts`.

Pass a test path after the helper command to run a focused selection. For example, add `../agent_workspace/tests/integration/test_forms.py`. The helper supplies the pytest configuration explicitly so selections outside `src` keep the same settings.

Integration coverage includes actual PostgreSQL registration/refund transactions, concurrent duplicates and approval races, failure rollback, real quota/lease accounting, cancellation cleanup, and native per-call approve/edit/reject review. The server fixture runs the actual `langgraph dev` command with production authentication, factories, and custom routes. Its workspace-owned model adapter avoids live provider calls; its real reflection executor uses an in-memory store and a disposable database completion marker in place of extraction/embeddings. A streaming connection is closed before completion, and the queued memory job must finish afterward. A separate application-lifespan check proves graceful shutdown drains queued reflection.

Package validation uses `python -m build --wheel --no-isolation` with output under `artifacts/dist`, installation into a fresh environment, and imports/resource reads from outside the checkout. The schema resource must match the canonical initialization SQL byte for byte. LangGraph CLI configuration and Dockerfile generation are separate from an actual Docker build.

For container validation, run `backend/.venv/Scripts/langgraph.exe up --config backend/src/langgraph.json` with Docker running and appropriate LangSmith credentials. The inspected workstation's Docker daemon was stopped, so local native-server results do not establish container behavior. Live model/embedding access, remote database security, and cloud deployment require separate verification; no test substitutes these claims with deterministic fixtures.

# Local development with LangHost

**Table of Contents**

- [1. Understand the backend components](#1-understand-the-backend-components)
- [2. Prepare Windows and Docker Desktop](#2-prepare-windows-and-docker-desktop)
- [3. Install the isolated LangHost environment](#3-install-the-isolated-langhost-environment)
- [4. Create the disposable databases](#4-create-the-disposable-databases)
- [5. Start LangHost and understand its addresses](#5-start-langhost-and-understand-its-addresses)
- [6. Test forms and both agents](#6-test-forms-and-both-agents)
- [7. Develop, restart, and inspect persistence](#7-develop-restart-and-inspect-persistence)
- [8. Verify the deployment container and clean up](#8-verify-the-deployment-container-and-clean-up)

## 1. Understand the backend components

The [backend package guide](README.md) defines two independent teams in `agent` and `fastapi`, with shared startup files at the backend root. Your application code defines agents, login, and refund operations. **LangHost** runs Agent Server with PostgreSQL conversation storage and Redis coordination. LangHost is an independent project, not a LangChain hosting service. Docker runs the database programs on your computer. Python runs your application outside Docker so editing and debugging remain simple.

```mermaid
%%{init: {'theme': 'default'}}%%
flowchart LR
    Browser[Browser or Python client] --> Server[LangHost and application code]
    Server --> Business[(Local business database)]
    Server --> Conversations[(Local conversation database)]
    Server --> Redis[Local Redis]
    Business --- Schemas[public: orders and accounts<br/>agent_data: budgets and extracted memory]
```

A **conversation** contains messages and saved execution progress. **Extracted long-term memory** contains selected facts produced after a turn. They have separate stores. Redis coordinates work and streaming; it is not the business database. Closing a browser does not stop LangHost. Stopping LangHost ends the process that owns pending reflection jobs.

We reuse one example: Demo Customer requests a refund for one seeded order; Demo Seller owns that order's store. The current canonical seed selects customer `26`, seller `205`, store `5`, order `2`. The setup helper reports their actual identifiers. Use your generated manifest as the authority.

**Before chapter 2**

- [ ] I can explain why there are two PostgreSQL databases and one Redis service.
- [ ] I understand local database work must not reach Supabase.

## 2. Prepare Windows and Docker Desktop

Use PowerShell from the repository root for every command unless a step says otherwise. A Python virtual environment is a directory containing a separate Python installation and packages. It does not run a server by itself.

```powershell
Set-Location 'D:\Semesters\Sesmester 8\Project A\Workspace\Sprint_2' # Enter this checkout.
Start-Process 'D:\Tools\DockerDesktop\app\Docker Desktop.exe' -WindowStyle Hidden # Start your installed Docker Desktop.
docker version # Wait until both Client and Server sections appear.
docker compose version # Confirm Docker Compose is available.
& 'D:/Tools/Python311/python.exe' --version # Confirm the installed Python 3.11 interpreter.
Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | Where-Object LocalPort -In 2024,2025,15432,16379 # Inspect the planned ports.
```

Docker Desktop must use Linux containers. If Docker reports a missing engine pipe, open Docker Desktop and finish any first-run or Windows Subsystem for Linux setup it requests. Wait for the engine to start, then repeat `docker version`. Installing Docker Desktop and running its engine are different steps. Do not terminate an unrelated process to free a port; stop your previous development server deliberately.

Port `2024` is for combined Python development; `8000` is for traditional-only development; `2025` is available for agent-only development or container verification. Do not run both uses of `2025` together. PostgreSQL uses local port `15432`; Redis uses `16379`.

**Before chapter 3**

- [ ] Docker reports a Server version and uses Linux containers.
- [ ] I know which process owns any occupied planned port.

## 3. Install the isolated LangHost environment

Keep the existing `backend/.env` for cloud operator settings. Use `backend/.venv-langhost` for this workflow; the old `backend/.venv` was removed at your request. No PowerShell activation is needed when calling the executable by path. Skip environment creation if `.venv-langhost` already exists.

```powershell
& 'D:/Tools/Python311/python.exe' -m venv backend/.venv-langhost # First run only; create the separate environment.
& backend/.venv-langhost/Scripts/python.exe -m pip install --cache-dir backend/.pip-cache --upgrade pip # Keep the package cache on D: and use a current resolver.
& backend/.venv-langhost/Scripts/python.exe -m pip install --cache-dir backend/.pip-cache -c backend/constraints-langhost.txt -r backend/requirements-dev.txt -e './backend/agent[server,dev]' -e './backend/fastapi[dev]' # Install both team packages and shared test tools.
& backend/.venv-langhost/Scripts/python.exe -m pip check # Expect no broken requirements.
& backend/.venv-langhost/Scripts/python.exe backend/agent_workspace/helpers/local_deployment.py configure # Generate ignored local settings once.
```

`constraints-langhost.txt` records the compatible runtime and package versions. The FastAPI and telemetry pins are necessary because Agent Server 0.11.1 selects an older telemetry family. The combined startup command does not require the optional LangGraph development server.

The helper creates `backend/.env.local`, leaving `.env` unchanged. It generates database passwords and two separate signing keys. An application JSON Web Token (JWT) signing key protects login tokens; the database reader signing key protects trusted database identity. They have different purposes.

Open `.env.local` in your editor. Replace only the `DEEPSEEK_API_KEY` and `OPENAI_API_KEY` placeholders with your provider keys if you want real chat and extracted memory. You may copy those two values from your existing `.env` privately. Keep every database setting local. Forms do not call a model; deterministic automated tests do not require real provider keys. Live chat and embedding calls can cost money.

Do not print, commit, or paste the local file into logs. `PROJECT_A_ENV_FILE` selects an explicit file for direct application callers. The local startup command performs additional target validation, replaces inherited database settings, and disables other dotenv loading. A missing selected file fails instead of falling back to `.env`.

**Before chapter 4**

- [ ] `pip check` succeeds in `.venv-langhost`.
- [ ] `.env.local` exists, and the existing `.env` is preserved.
- [ ] Provider placeholders are replaced only if I intend to make paid provider calls.

## 4. Create the disposable databases

The helper starts Docker PostgreSQL and Redis, waits for their health checks, then initializes the business database. It reads the canonical SQL under `script/postgresql_initialization`: business tables, synthetic rows, reader security, agent-data schema, and budget tables. It also enables the vector extension for memory search.

```powershell
& backend/.venv-langhost/Scripts/python.exe backend/agent_workspace/helpers/local_deployment.py up # Start and seed local dependencies.
& backend/.venv-langhost/Scripts/python.exe backend/agent_workspace/tests/smoke/check_local_stores.py # Verify real vector-store setup without requesting embeddings.
$demo = Get-Content backend/agent_workspace/artifacts/local-demo.json -Raw | ConvertFrom-Json # Load actual synthetic identifiers.
$demo # Display account, seller, store, and order identifiers; no passwords or tokens.
```

| Database | Contents |
| --- | --- |
| `project_a_local` | `public` business tables; `agent_data` budgets and memory; reader security schemas |
| `project_a_conversations_local` | LangHost conversations and checkpoints, initialized when LangHost starts |

Synthetic SQL passwords such as `default_1` start as placeholders, not real password hashes. Fresh local setup explicitly converts every canonical customer/seller placeholder to an Argon2 hash. Each account retains its canonical email and uses `default_<account_id>` as its **synthetic demonstration password**. For example, customer 18 uses `customer18@market-demo.local` and `default_18`. Existing valid hashes are preserved. These public demonstration passwords are unsuitable for real accounts.

| Account | Email | Local-only password |
| --- | --- | --- |
| Demo Customer | `customer26@market-demo.local` | `default_26` |
| Demo Seller | `seller205@market-demo.local` | `default_205` |

For an already initialized local database, prepare its remaining placeholders explicitly without resetting data:

```powershell
& backend/.venv-langhost/Scripts/python.exe backend/agent_workspace/helpers/synthetic_logins.py --env-file backend/.env.local # Inspect canonical account counts without writing.
& backend/.venv-langhost/Scripts/python.exe backend/agent_workspace/helpers/synthetic_logins.py --env-file backend/.env.local --apply # Convert exact seed placeholders while retaining account IDs, wallets, orders, and existing hashes.
```

Both traditional login portals and compatibility login accept these existing seed addresses. New registration still requires an ordinary email address. Login itself never accepts or converts a plaintext stored credential.

The helper preserves their seeded ownership relationship. It chooses a delivered order without an active refund complaint. A successful setup marker makes repeated `up` calls retain data. If initialization failed partway, or a retained database still uses the older schema without receiver fields and saved addresses, the helper refuses to overwrite it; chapter 8 explains the explicit disposable reset. Updating SQL files does not migrate existing databases. Stop the backend before deliberately resetting disposable data; the reset also removes local conversations.

The store smoke check creates the actual `agent_data` memory/retrieval tables and checks `vector(3072)`. It constructs provider clients but sends no model or embedding request. This proves schema readiness, not successful extracted memory.

Local database transport does not use encryption because connections stay on loopback or the private Docker network. Supabase deployment connections use encrypted transport. The helper rejects remote database profiles before connecting.

**Before chapter 5**

- [ ] Both containers are healthy and the helper reports a demonstration order.
- [ ] I understand an ordinary stop preserves data and an explicit reset removes it.
- [ ] I can distinguish canonical application SQL from LangHost conversation migrations.

## 5. Start LangHost and understand its addresses

```powershell
$env:PYTHONUTF8 = '1' # Enable readable Windows command-line output.
Push-Location backend # Enter the application configuration directory.
& ./.venv-langhost/Scripts/python.exe serve.py --local --reload # Start LangHost on loopback port 2024.
Pop-Location # Return after stopping the foreground server with Ctrl+C.
```

Keep this terminal open. Open a second terminal at the repository root for client commands. The startup command sets the working directory correctly for graph and authentication imports. `--reload` restarts the backend after Python changes; it does not delete PostgreSQL data.

Use this project startup command rather than bare `langhost serve`. The pinned release needs compatibility adapters for custom-app startup, persisted custom authentication, and public run preferences. The command also selects the Windows event loop required by asynchronous PostgreSQL connections. These adapters preserve the standard routes and request bodies.

| Address | Purpose |
| --- | --- |
| `http://127.0.0.1:2024/api/health` | Public process health; expected `{"status":"healthy"}` |
| `http://127.0.0.1:2024/docs` | Agent Server documentation, normally rendered with Scalar |
| `http://127.0.0.1:2024/api/docs` | Swagger UI for only the custom FastAPI endpoints |
| `http://127.0.0.1:2024/api/openapi.json` | Machine-readable custom endpoint description |
| `https://smith.langchain.com/studio/?baseUrl=http://127.0.0.1:2024` | Studio connected to this local backend |

An Application Programming Interface (API) is the set of requests clients can send. Scalar and Swagger UI display API documentation; neither is your backend hosting provider. The health route does not prove every database and model is working. Login and a completed run are stronger checks.

Studio must send your application's `Authorization: Bearer <access_token>` header. Use Studio's connection/header settings when available. A LangSmith login is not an application-account login, and Studio authentication fallback is disabled. If your Studio version cannot configure the header, use the Python client in chapter 6. Never put a token into a URL.

If startup reports a signing-key problem, confirm you ran `configure` and selected local startup. If it reports database connection refusal, repeat chapter 4. A browser cannot connect after the server exits.

**Before chapter 6**

- [ ] Health returns `healthy`, and both documentation addresses load.
- [ ] I understand documentation pages and agent conversations are different interfaces.

## 6. Test forms and both agents

In the second PowerShell terminal, load the manifest and log in. A token belongs in the request header. The body contains form values; it does not contain the account identity.

```powershell
$base = 'http://127.0.0.1:2024' # Select the local backend.
$demo = Get-Content backend/agent_workspace/artifacts/local-demo.json -Raw | ConvertFrom-Json # Reuse the seeded example.
$customerBody = @{email=$demo.customer_email; password="default_$($demo.customer_id)"} | ConvertTo-Json # Use the canonical synthetic customer password.
$customer = Invoke-RestMethod "$base/api/auth/login" -Method Post -ContentType 'application/json' -Body $customerBody # Receive a token without printing it.
$customerHeaders = @{Authorization="Bearer $($customer.access_token)"} # Authenticate later customer requests.
$sellerBody = @{email=$demo.seller_email; password="default_$($demo.seller_id)"} | ConvertTo-Json # Use the canonical synthetic seller password.
$seller = Invoke-RestMethod "$base/api/auth/login" -Method Post -ContentType 'application/json' -Body $sellerBody # Receive the seller token.
$sellerHeaders = @{Authorization="Bearer $($seller.access_token)"} # Use the correct role for approval.
$refundBody = @{order_id=$demo.order_id; description='The delivered item is damaged.'} | ConvertTo-Json # Submit only declared form fields.
$refund = Invoke-RestMethod "$base/api/request_customer_refund" -Method Post -Headers $customerHeaders -ContentType 'application/json' -Body $refundBody # Expect a pending complaint.
$refund # Inspect complaint_id, pending status, and the decimal-string amount.
$approvalBody = @{complaint_id=$refund.complaint_id} | ConvertTo-Json # Reference that exact complaint.
$approval = Invoke-RestMethod "$base/api/approve_customer_refund_complaint" -Method Post -Headers $sellerHeaders -ContentType 'application/json' -Body $approvalBody # Credit the wallet once.
$approval # Inspect approved status and the resulting decimal-string wallet balance.
```

These form requests execute database operations immediately and do not call a language model. Repeating the request or approval should return `409 Conflict`. A customer calling seller approval should receive `403 Forbidden`. Sending an `account_id` in the refund body should receive `422`. An absent or expired token should receive `401`.

For signup, open `/api/docs`, expand `POST /api/auth/signup`, and submit a new customer with `name`, a unique valid `email`, `password`, and `role="customer"`. Expect `201` and public account details. Seller signup additionally needs `store_name`; it creates a new store. A new signup does not automatically own the seeded order. In Swagger UI, use **Authorize** with the access token from login for protected routes.

Refund requests require an owned `delivered` or `delivered_complaint` order without a pending/approved refund complaint. Delivery and other complaints accept any owned order status, still mark the order `delivered_complaint`, and allow repeated reviews by the owning seller without wallet changes. This phase uses exactly the selected refund conditions and adds no payment-proof requirement. In Optimaval, expand **Action result** on a denied refund tool to read the full `POL-RF-001` or `POL-RF-002` description; traditional form errors remain concise.

For chat, use the following Python example in PowerShell. It logs in independently and streams events for both variants. Real provider keys are required. Do not infer successful model access from a successful form request.

```powershell
@'
import asyncio  # Run the asynchronous client.
import httpx  # Log in through the custom API.
from langgraph_sdk import get_client  # Use the standard Agent Server client.
async def main() -> None:  # Keep the example in one asynchronous function.
    async with httpx.AsyncClient(base_url="http://127.0.0.1:2024", trust_env=False) as http:  # Connect to loopback.
        response = await http.post("/api/auth/login", json={"email":"customer26@market-demo.local","password":"default_26"})  # Authenticate the canonical demo customer.
        response.raise_for_status()  # Stop on failed login.
    client = get_client(url="http://127.0.0.1:2024", headers={"Authorization":"Bearer " + response.json()["access_token"]})  # Keep the token in a header.
    for graph in ("agent_with_security_control", "agent_without_security_control"):  # Test both registered variants.
        mode: str = "secure" if graph == "agent_with_security_control" else "comparison"  # Fix the graph choice for this conversation.
        thread = await client.threads.create(metadata={"security_mode": mode, "thinking_mode": "off", "title": "Local example"})  # Create an owner-scoped conversation.
        print(graph, thread["thread_id"])  # Save the identifier for chapter 7.
        async for event in client.runs.stream(thread["thread_id"], graph, input={"messages":[{"role":"user","content":"Hello"}]}, context={"thinking_mode":"off", "user_timezone":"UTC"}, stream_mode="updates", on_disconnect="continue"):  # Stream a small model-backed turn with mandatory memory and refund review.
            print(event.event)  # Inspect event names without exposing tokens.
asyncio.run(main())  # Execute the demonstration.
'@ | & backend/.venv-langhost/Scripts/python.exe - # Run the example in the isolated environment.
```

For human review, use an eligible delivered local order and ask the agent to request its refund. Both variants always pause before either refund tool. Read the actual `id` from the returned interrupt and resume with `command={"resume":{interrupt_id:{"type":"approve"}}}`. An edit uses the same ID with `{"type":"edit","edited_action":{"name":"request_customer_refund","args":{"order_id":2,"description":"Edited description"}}}`; substitute your actual order. Reject uses `{"type":"reject","message":"Do not submit"}`. The pending tool name and declared arguments are validated, and obsolete IDs return a conflict. Resume as the owner. Form endpoints execute directly and never create chat review interrupts. Do not reset ordinary local records merely to repeat this example; create another designated order or use the disposable automated suite.

For repeatable review, isolation, refund-race, and budget checks without paid provider calls, run the automated suite rather than relying on a model to choose a particular tool:

```powershell
& backend/.venv-langhost/Scripts/python.exe backend/agent_workspace/helpers/run_langhost_checks.py # Use throwaway test databases, actual LangHost, and deterministic model adapters.
```

The React storefront is now connected to all 32 traditional endpoints. In a second PowerShell terminal, start it from the repository root:

```powershell
Push-Location frontend # Enter the separate browser application.
npm.cmd ci # Install the locked frontend packages.
if (-not (Test-Path .env.local)) { Copy-Item .env.example .env.local } # Use the local public API origin without overwriting existing settings.
npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort # Open http://127.0.0.1:5173 while LangHost remains on port 2024.
Pop-Location # Return after stopping Vite with Ctrl+C.
```

Follow the [frontend wallet example](../frontend/README.md#3-test-the-wallet-example) with newly registered customer and seller accounts. New customers receive 10000000.00 VND; the existing seeded customer keeps its seeded balance. A 100000.00 item plus 30000.00 shipping totals 130000.00. Creation reserves stock without changing the wallet; payment leaves 9870000.00. Delivery followed by approved refund restores 10000000.00. The seller cannot confirm payment. These flows do not call a model and do not need real provider keys.

The backend allows exact local Vite origins by default. If you select another port, add its exact origin to `CORS_CONFIG` in the selected `.env.local` and restart LangHost. Do not add a wildcard. The frontend's `VITE_API_BASE_URL` contains only the public backend origin, never database or signing credentials.

Open **http://127.0.0.1:5173/optimaval/chat** for Optimaval. Sign in using the existing customer/seller login. Secure and thinking Off are defaults. Choose Comparison only before a conversation is created; change thinking between completed turns. Example prompts fill the composer. Enter sends, Shift+Enter adds a line, and Stop interrupts accepted work without undoing a committed action. Conversation URLs reopen owned history. The optional diagnostics panel distinguishes estimated context, provider tokens, the account token window, call caps, and Secure concurrency. The three removed memory/review/budget context flags now return `422`.

The memory subpage shows exactly Semantic, Episodic, and Procedural. A confirmed clear removes one complete type and invalidates older accepted reflection; a later turn may learn from saved history again. Viewing/clearing calls no model or embedding provider. Seller-only Uploaded documents defaults to Private. Upload one UTF-8 `.txt`/`.md` or text `.pdf`, at most 5 MiB, 50 PDF pages, 100000 extracted characters, and 128 chunks. Public documents are searchable by authenticated accounts; Private documents only by their seller. Management shows file metadata without contents. Original-file retention/download and optical character recognition are outside this version. The header appearance button switches the whole site between saved light/dark themes.

**Before chapter 7**

- [ ] The form request is pending, approval credits once, and a repeated approval conflicts.
- [ ] Both graph identifiers work, or I have recorded a specific provider failure separately.
- [ ] I understand a review decision resumes a paused chat run rather than submitting a form.
- [ ] The frontend can create a pending order and pay its confirmed total from the customer wallet.
- [ ] Optimaval restores a conversation and a pending review after refresh; my account sees exactly three memory types.
- [ ] A seller can list/delete their own uploaded files, and a customer cannot open document management.

## 7. Develop, restart, and inspect persistence

Edit Python source while `--reload` runs. Set debugger breakpoints by launching the `serve.py` script with arguments `--local --reload`, using `.venv-langhost` and `backend` as the working directory. For predictable breakpoints, omit reload so there is only one server process. Never attach a debugger to the real Render deployment through this guide.

Keep **one backend worker**. Memory clearing/reflection and document upload/deletion use process-local operation locks. Lazy store construction is serialized, and shared store migrations additionally use a PostgreSQL advisory lock. This prevents concurrent first-use setup from racing, but it does not make operation locks work across multiple replicas. Conversation checkpoints persist separately from the in-process delayed reflection queue.

Save a thread identifier from chapter 6. Stop LangHost with Ctrl+C and restart it with the chapter 5 command. Log in again, then retrieve that thread with the standard client or authenticated `GET /threads/<thread_id>`. Its messages should remain because conversation storage is PostgreSQL. Another account must not retrieve or resume it.

Redis can be restarted independently:

```powershell
docker compose --env-file backend/.env.local -f backend/compose.local.yaml restart redis # Restart coordination without deleting conversation rows.
```

An active stream may disconnect while Redis restarts. Reconnect and inspect the saved thread; do not automatically submit the same refund again. A persisted conversation is not a guarantee that every active operation completed during a failure.

To test extracted memory manually, enable memory and tell the agent, “I prefer Vietnamese.” Wait for a completed turn, close the client, and leave LangHost running for at least the 60-second reflection delay plus provider processing time. Inspect `agent_data` memory namespaces using an authorized operator connection, or ask in a later turn. Missing provider credentials or an embedding error means the memory check has not passed. The automated suite separately proves detached scheduling with deterministic extraction adapters.

`on_disconnect="continue"` lets an accepted run continue when its streaming client disappears. Logout discards a token; it does not shut down the server. Graceful shutdown drains reflection before stores close. A forced kill, reload, or crash can lose pending process-owned work. Redis and PostgreSQL do not turn that reflection executor into a durable queue.

Read logs for error categories and request status. Avoid printing configuration, authorization headers, full conversations, or tokens. The comparison graph retains deliberately disabled controls; use synthetic local data while exploring it.

**Before chapter 8**

- [ ] A saved owner thread remains retrievable after a server restart.
- [ ] I can explain why extracted memory and conversation persistence have different failure limits.
- [ ] I record deterministic scheduling checks separately from live extraction checks.

## 8. Verify the deployment container and clean up

The image contains the same startup command intended for Render. It has no embedded `.env` or synthetic SQL and runs as a non-root user. Initialize the local dependencies with chapter 4 first.

```powershell
& backend/.venv-langhost/Scripts/python.exe backend/agent_workspace/helpers/local_deployment.py image # Build the Linux deployment image.
& backend/.venv-langhost/Scripts/python.exe backend/agent_workspace/helpers/local_deployment.py container # Start the image on local port 2025.
Invoke-RestMethod 'http://127.0.0.1:2025/api/health' # Verify the alternate port and container routing.
docker stats --no-stream project-a-langhost-local-app-1 # Measure current memory use; idle use is not peak use.
```

Repeat chapter 6 with `$base='http://127.0.0.1:2025'`. The same local business data is shared, so a previously approved refund remains approved. Use an explicit reset for a fresh form scenario. The Python chat example has its own URL literals; change both to `2025` when testing the container.

```powershell
& backend/.venv-langhost/Scripts/python.exe backend/agent_workspace/helpers/local_deployment.py stop # Stop this stack and preserve its volumes.
& backend/.venv-langhost/Scripts/python.exe backend/agent_workspace/helpers/local_deployment.py up # Restart with retained local data.
```

When you deliberately want to delete **all disposable local business and conversation data**, stop the foreground Python server and run:

```powershell
& backend/.venv-langhost/Scripts/python.exe backend/agent_workspace/helpers/local_deployment.py reset # Delete only this named local stack's volumes and manifest.
& backend/.venv-langhost/Scripts/python.exe backend/agent_workspace/helpers/local_deployment.py up # Recreate and reseed the local databases.
```

Reset also clears local conversations; it does not touch Supabase or the existing `.env`. Do not delete `.env.local` while retaining its database volume: its passwords must continue matching. If you intentionally regenerate credentials, reset the disposable stack first.

| Symptom | Next check |
| --- | --- |
| Engine pipe missing | Start Docker Desktop and wait for Server readiness. |
| Local target validation fails | Restore generated local database settings; never substitute Supabase. |
| Partial setup marker missing | Inspect the safe failure category; reset only this disposable stack. |
| Login rejects synthetic passwords | Confirm the role and canonical email, then explicitly prepare remaining placeholders with `synthetic_logins.py --env-file backend/.env.local --apply`. |
| Refund returns conflict | The order already has an active refund; reset for a fresh scenario. |
| Chat fails but forms work | Check provider keys, provider availability, and model errors separately. |
| Vector dimension mismatch | Inspect the local `agent_data` store; do not rebuild remote vectors as a local fix. |
| Render deployment question | Continue with [the Render guide](production_deployment_guide.md). |

**Completion checklist**

- [ ] Local database isolation, form behavior, and graph behavior have each been checked.
- [ ] The image health check succeeds on port 2025; measured memory and test limits are recorded.
- [ ] I know the difference between stopping the stack and deleting its disposable data.
- [ ] I have read the verification record in [the testing guide](agent_workspace/TESTING.md) before assuming any cloud result.

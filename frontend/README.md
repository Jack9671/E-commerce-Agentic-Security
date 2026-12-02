# Common Days frontend

**Table of Contents**

- [1. Understand the connection](#1-understand-the-connection)
- [2. Run locally on Windows](#2-run-locally-on-windows)
- [3. Test the wallet example](#3-test-the-wallet-example)
- [4. Prepare Vercel and Render](#4-prepare-vercel-and-render)
- [5. Verify changes and handle failures](#5-verify-changes-and-handle-failures)
- [6. Use Optimaval](#6-use-optimaval)

## 1. Understand the connection

React renders the storefront and Optimaval assistant workspace. Vite runs development and builds static files. The browser uses the typed [traditional API client](src/lib/api.ts) for commerce and the official [LangGraph client](src/lib/optimaval.ts) for native conversations. PostgreSQL owns business records, conversations, account memory, and searchable document text. Traditional form requests do not create agent runs or call models.

The frontend stores the access token in `sessionStorage`; the cart draft, address-directory cache, and explicit light/dark preference and non-private panel widths/launcher position may use browser storage. Private conversations and business records are not persisted there. Refresh restores the account through `/api/auth/me`; logout/expiry clears private state. There is no refresh-token or token-revocation flow.

Use this example throughout: a new customer receives **10000000.00 VND**. An item costs **100000.00** and shipping costs **30000.00**, so the backend saves **130000.00** as the total. Payment leaves **9870000.00**. A paid cancellation or approved full refund restores **10000000.00** once. Existing customer balances are unchanged.

## 2. Run locally on Windows

Start Docker Desktop and follow the [backend local guide](../backend/local_deployment_guide.md) first. That guide creates disposable local databases without reading Supabase credentials. The former `backend/.venv` is no longer required; use `backend/.venv-langhost`.

From the repository root in one PowerShell terminal:

```powershell
Set-Location 'D:\Semesters\Sesmester 8\Project A\Workspace\Sprint_2' # Enter this checkout.
& backend/.venv-langhost/Scripts/python.exe backend/agent_workspace/helpers/local_deployment.py up # Start the local PostgreSQL and Redis stack; seed only an empty marked local database.
Set-Location backend # Resolve the backend package and server configuration.
& ./.venv-langhost/Scripts/python.exe serve.py --local --reload # Start LangHost at http://127.0.0.1:2024.
```

In a second PowerShell terminal, install dependencies on first setup or after `package-lock.json` changes. Stop any running frontend development server or test command with **Ctrl+C** before installing: `npm ci` replaces `node_modules`, and Windows prevents replacement of a loaded native module. If installation fails, resolve that failure before starting Vite.

```powershell
Set-Location 'D:\Semesters\Sesmester 8\Project A\Workspace\Sprint_2\frontend' # Enter the Vite project.
node --version # This checkout was verified with Node.js 24.18.0.
npm.cmd ci # Install the package-lock.json versions.
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed. Stop here and resolve the npm error.' } # Require a successful installation.
if (-not (Test-Path -LiteralPath .env.local)) { Copy-Item -LiteralPath .env.example -Destination .env.local } # Preserve existing local settings.
```

After successful installation, start the frontend. For an ordinary restart, use only these commands:

```powershell
Set-Location 'D:\Semesters\Sesmester 8\Project A\Workspace\Sprint_2\frontend' # Enter the frontend folder.
npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort # Open http://127.0.0.1:5173.
```

`frontend/.env.local` contains only `VITE_API_BASE_URL=http://127.0.0.1:2024`. Backend health is `http://127.0.0.1:2024/api/health`; custom interactive documentation is `/api/docs`, while `/docs` also describes Agent Server endpoints. Start both processes; the frontend development server does not start the backend. Restart Vite after changing its environment file.

The existing assets are already under `public/images`. Linux filenames are case-sensitive: the homepage uses `NewVibe.png`. Do not introduce a `Newvibe.png` reference.

## 3. Test the wallet example

Use two independent browser sessions: one customer and one seller. Use new local test email addresses and passwords of 8–128 characters. A seller registration creates a new store; it cannot claim an existing store.

1. Register a customer through Account and check the wallet in the account menu: **10.000.000 VND**.
2. Register a seller in the other browser session. Add `Cotton Tee Example`, price `100000`, stock `5`. An image URL is optional. Gender/category are derived from the name; they are not independent editable fields.
3. In the customer session, search for the item and add it to the initially empty cart. Add a saved address. If the external address directory fails, enter the province and ward manually.
4. Choose **CHECK OUT**, select the address, and choose **CONTINUE TO PAYMENT**. This reserves stock and creates a pending order. The wallet is unchanged; the confirmed total is **130.000 VND**.
5. Choose **PAY FROM WALLET**. The order becomes paid and the wallet becomes **9.870.000 VND**.
6. In the seller session, refresh Orders, choose **Mark Shipped**, then **Mark Delivered**. Sellers cannot mark an order paid.
7. In the customer session, refresh Orders and submit a refund complaint for that delivered order.
8. In the seller session, approve the complaint and inspect Refund Transactions. In the customer session, refresh the account and verify **10.000.000 VND**. The order stays `delivered_complaint`; refund approval does not restore stock.

Also create another order and cancel it after payment. Its full total, including shipping, returns once. If payment reports insufficient funds, the order stays pending: use **Pay** or **Cancel Order** on Orders, or **View pending order** in checkout. Do not repeat order creation after a timeout without inspecting Orders first; a request may already have committed.

Details buttons load the current order or complaint from the backend. Saved-address changes do not rewrite historical shipping addresses. To change the default address, unset the existing default first. An item referenced by an order cannot be deleted; set its available stock to zero instead.

Refund requests accept owned orders with `delivered` or `delivered_complaint` status and no pending or approved refund complaint. Delivery and Other complaints accept any owned order status, including pending and canceled. Change Complaint Type if the refund selector is empty. Every complaint changes the order to `delivered_complaint`; sellers can revise non-refund reviews repeatedly without changing a wallet. Refund reviews still require a pending refund. This phase deliberately adds no payment-proof requirement, so an unpaid order changed by a non-refund complaint can qualify for a seller-approved refund under the selected three conditions.

## 4. Prepare Vercel and Render

Use the [Render guide](../backend/production_deployment_guide.md) to prepare the HTTPS backend. No cloud service is created by a local build. Free Render hosting is a demonstration with sleep/restart limits, not continuously available production hosting.

Configure the Vercel project as follows, following [Vercel's Vite guidance](https://vercel.com/docs/frameworks/frontend/vite):

| Setting | Value |
| --- | --- |
| Framework | Vite |
| Root Directory | `frontend` |
| Install Command | `npm ci` |
| Build Command | `npm run build` |
| Output Directory | `dist` |
| Node.js | 24.x, matching the locally tested major version |
| `VITE_API_BASE_URL` | Your public backend origin, such as `https://YOUR-BACKEND.onrender.com`, with no `/api` suffix |

Set the public backend variable separately for Production and approved Preview deployments. Redeploy after changing it: Vite embeds it at build time. Production builds reject missing values, localhost, and non-HTTPS origins. The SPA (single-page application) rewrite in [vercel.json](vercel.json) lets direct `/orders`, `/complaints`, and `/seller` requests load React.

`VITE_` variables are public browser-bundle values. Never put database passwords, JWT signing secrets, or model-provider keys there. See [Vite environment variables](https://vite.dev/guide/env-and-mode.html).

On the Render backend, set `CORS_CONFIG` to a JSON object whose `allow_origins` is the exact approved frontend-origin list, for example `{"allow_origins":["https://YOUR-FRONTEND.vercel.app"]}`. Add each approved preview address explicitly. Include local origins only when you intend to use that deployed backend from those origins. An origin contains scheme, hostname, and optional port, with no path or trailing slash. Do not use `*.vercel.app`. The backend supplies the required methods and `Authorization`/`Content-Type` headers through LangHost's outer middleware. See [Cross-Origin Resource Sharing](https://fastapi.tiangolo.com/tutorial/cors/).

After deployment, visit the Vercel address, refresh each direct route, register designated test accounts, and repeat the wallet example using deliberately created test records. Check allowed and denied origins. Live Vercel/Render/Supabase checks remain pending until performed on the actual deployment.

## 5. Verify changes and handle failures

Run the [frontend checks](agent_workspace/TESTING.md), [backend checks](../backend/agent_workspace/TESTING.md), asset-case check, and production build before publishing. Browser checks create fresh disposable databases and use the actual local LangHost server.

| Symptom | Check |
| --- | --- |
| `npm ci` reports `EPERM` when removing a `.node` file | Stop this frontend's Vite/test processes, then rerun `npm ci`. A loaded native module can prevent replacement on Windows. |
| `'vite' is not recognized` after a failed installation | Complete `npm ci` successfully before running the development command. |
| Catalog request cannot connect | Keep LangHost running and open `/api/health`; confirm the frontend backend-origin setting. |
| Browser reports a CORS error | Match the browser's exact origin in the backend's `CORS_CONFIG`, then restart/redeploy the backend. |
| Login fails for seeded accounts | Use the correct role, canonical email such as `customer18@market-demo.local`, and synthetic password `default_18`; the selected database must have completed the backend guide's explicit Argon2 preparation. |
| Default-address conflict | Unset the old default, then set the intended default. |
| Payment fails | Keep the pending order and inspect it before retrying payment or canceling. |
| Render's first request is slow | Wait for the free service's cold start; do not automatically repeat a write. |
| Production build rejects localhost | Set the real public HTTPS backend origin in the build environment. |

Failed forms retain their entered values. Buttons prevent duplicate in-flight submission. Logout and invalid authentication clear private state, and obsolete requests cannot populate another account's screen. Browser tests disable network traces to avoid recording bearer credentials.

## 6. Use Optimaval

Start the backend and frontend with chapter 2, then open **http://127.0.0.1:5173/optimaval/chat**. The floating Optimaval symbol opens side chat, whose **Open full Optimaval** link opens the same full workspace. Sign in using your current customer or seller account. The sun/moon control changes the entire site's theme; light is the default, and your explicit choice survives refresh.

| Subpage | What you can do |
| --- | --- |
| Chat | Create, rename, delete, and reopen owned conversations; change Off/Low/High/Max thinking between turns |
| Agent Memory | View exactly Semantic, Episodic, and Procedural; confirm clearing one complete type |
| Uploaded Documents | Seller only: upload PDF/Markdown/UTF-8 text, choose Private/Public, list file metadata, and delete selected files |

Open Optimaval using the floating bottom-right symbol. Drag the symbol to move it; its glow appears on hover or keyboard focus. The side panel and full page use the same protected assistant. Deleting the current conversation also clears its unsent draft. Resize the storefront/chat divider or choose **Open full Optimaval** to transfer the same conversation, draft, stream, and pending review to the full page. Memory and seller documents stay on the full page. Resize the full page conversation sidebar using its divider; rename and delete buttons belong to each conversation row. Start with **Hello**. Example prompt buttons fill the composer and wait for Send. Enter sends; Shift+Enter adds a line. The browser sends timezone and an optional explicitly shared location, but no account identity or policy switches. The conversation's `/optimaval/chat/{thread_id}` address is useful for reopening it; another account cannot use that address to read it.

Open **Account > Settings > Share Location With Optimaval** to opt in for the current session. The browser asks permission only after you enable it. Coordinates are sent through the backend to Geoapify for an approximate readable address; Settings shows the result and both chat surfaces receive it with device accuracy and capture time. Provider errors keep fresh coordinates usable and show a separate explanation. Readings are reused for 15 minutes, then refreshed once before an intentional chat submission. There is no continuous movement tracking. Disabling sharing, logout, account changes, or reload clears the current location; pending browser/provider responses cannot restore it. This does not remove earlier conversation content or revoke browser site permission. You can also state your city directly in chat. The old chat location controls remain absent.

The reasoning selector sits beside Send on both chat surfaces and shows the selected level while closed. Opening it displays the **Reasoning** heading above Off/Low/High/Max; the centered menu highlights the current choice and its tooltip also names that level. Use arrow keys to explore choices, Enter to confirm, and Escape to cancel. Use **Agent Budget** in the full-page prompt region to inspect estimated context size, provider usage, token allowance, call caps, and run concurrency. These are separate measurements. Unknown provider usage remains Unavailable. Close the panel to stop account-usage polling. On a narrow screen, history and Agent Budget use drawers; Escape closes a drawer.

For a refund demonstration, use a delivered order owned by your customer, such as the deliberately created order from chapter 3. Ask Optimaval to request a refund and include its actual order ID and a description. **The assistant pauses before the refund tool.** Approve executes the proposed arguments, Edit exposes only declared tool fields, and Reject skips the tool. The seller later reviews Optimaval's proposed complaint approval in their own conversation. The agent rechecks role, ownership, and refund rules after edits. Traditional refund forms still execute directly.

Stop interrupts a run; it cannot reverse a business action that already committed. Ordinary in-app page changes retain the account-scoped chat controller. Closing the browser tab or logging out detaches the browser and leaves accepted work running. Return to the conversation to retrieve its saved checkpoint or rejoin a live run. If a connection fails, use **Recover status** before deciding to submit anything again. The client never automatically repeats an uncertain message or review decision.

Memory is shared across that account's conversations and both modes. Reflection normally starts after about 60 seconds and continues independently of the browser. Viewing/clearing memory makes no model or embedding call. Clearing Semantic retains Episodic/Procedural and invalidates older accepted reflection; a later turn may learn the same information from saved chat history. Abrupt backend loss can still discard queued reflection.

Seller uploads default to Private. Public documents are searchable by authenticated customers and sellers; Private documents are searchable only by their owner. Management lists only that seller's own files, including public files. Limits are 5 MiB/file, 50 PDF pages, 100000 extracted characters, and 128 chunks. Encrypted PDFs, scans without text, and invalid encodings are rejected. Only metadata and searchable text are stored; no original-file download is provided. Chat shows filename/page citations where available. Identical repeat uploads reuse the completed index.

Real chat/reflection needs the backend's DeepSeek key; document and memory search/indexing needs its OpenAI key. These keys stay on the backend. The [testing guide](agent_workspace/TESTING.md) explains deterministic Playwright checks and the separately bounded real-provider check.

For independent backend development, optional `VITE_AGENT_API_BASE_URL` selects the agent origin. It defaults to `VITE_API_BASE_URL`, so the combined Render service still requires one backend origin. See the [backend package guide](../backend/README.md).

Chat supports clipboard image paste and drag-and-drop in both full and compact views. The composer omits the attachment picker, image guidance, and keyboard-hint footer. Add up to four still JPEG, PNG, or WebP files per message, each up to five MiB (8192 pixels per side and twenty megapixels maximum). Text is optional. Previews can be removed before sending; failed or uncertain sends preserve the draft. Submitted images are saved with the owned conversation and sent to DeepSeek. Text redaction does not alter the contents of images. A complete provider request over 32 MiB requires a new conversation. Unsaved attachments remain only in application memory and clear on logout or conversation changes.

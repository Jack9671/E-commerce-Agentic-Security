# Frontend testing guide

**Table of Contents**

- 1. Placement
- 2. Reuse and execution

## 1. Placement

Follow the [root rules](../../AGENTS.md) and [frontend map](AGENTS.md). All future agent-written frontend testing code belongs here, including permanent regression tests, exploratory checks, and browser automation scripts.

| Workspace-relative path | Contents |
| --- | --- |
| `tests/unit` | Isolated UI logic and component tests |
| `tests/integration` | Feature/API integration and end-to-end checks |
| `tests/smoke` | Minimal render, startup, or browser checks |
| `fixtures` | Small synthetic UI/API inputs |
| `helpers` | Shared testing and browser utilities |
| `artifacts` | Disposable screenshots, traces, reports, and logs; ignored by Git |

Create directories when useful files are added. Keep reusable tests, helpers, and synthetic fixtures visible to Git.

Example: place a future refund-screen render check under `tests/smoke`, and save its disposable screenshots under `artifacts`.

## 2. Reuse and execution

Use Node.js 24.x and `npm ci` in `frontend`. Tests are configured here rather than mixed into application source.

On Windows, stop the frontend's Vite, Vitest, and Playwright processes before `npm ci`; a running Vite process can hold `lightningcss.win32-x64-msvc.node` open and cause `EPERM`. A failed clean install can leave `node_modules/.bin/vite.cmd` absent. Finish the installation before attempting startup; ordinary restarts do not require another installation.

```powershell
Set-Location frontend # Run from the repository root.
npm.cmd test # Run Vitest and React Testing Library in jsdom without a backend.
npm.cmd run check:assets # Verify exact static asset filename casing, including on Windows.
$env:VITE_API_BASE_URL = 'https://backend.example.invalid' # Compile-only placeholder; replace with the real HTTPS backend origin for a usable deployment.
npm.cmd run build # Type-check and build the production bundle.
Remove-Item Env:VITE_API_BASE_URL # Do not let a compile-only address affect later local development.
npm.cmd audit # Inspect installed dependency advisories.
Set-Location .. # Return to the repository root.
```

The Vitest/React Testing Library checks cover bearer headers, 401/account cleanup, stale session responses and native stream handshakes, validation without write retries, exact money, multipart boundaries, exact per-call interrupt IDs, review edits/failure retention, duplicate approval clicks, theme persistence, and complaint eligibility/review controls. The production build and asset-case check pass. Additional checks cover saved width preferences and viewport clamping, restored conversation links, account changes, stale thread-level reviews versus current checkpoint tasks, browser/manual location, the exact acquisition options, expiry, support/security errors, permission denial, unavailability, timeout, and late callbacks after clearing. SDK/Markdown dependencies are locked; Optimaval loads as a separate route chunk so the initial storefront bundle does not include its client and renderer.

[History tests](tests/unit/chat-history.test.ts) cover older duplicate tool results, final-status preservation, distinct executions of the same tool, and legacy records without call IDs. Chat recovery tests verify normalization on both checkpoint restoration and live values events. The existing native chat/review browser scenario checks that completed cards have unique tool-call IDs after execution and recovery.

[Reasoning selector unit checks](tests/unit/reasoning-select.test.tsx) cover heading visibility, pointer selection, keyboard exploration/commit/cancel, no form submission, outside click, blur, and disabled-state dismissal.

[Composer controls](tests/integration/composer-controls.spec.ts) is a layout-only Playwright check with synthetic intercepted account, history, and usage responses. It runs without PostgreSQL or model calls, verifies the selected level inside both prompt forms, a Reasoning heading inside the DOM listbox, all four choices, rendered text centering within one pixel, automatic width growth with larger text, and the selected-level tooltip, Agent Budget keyboard opening without submission, draft/preference continuity, panel resizing, and readable controls in both themes at 1440 x 900, 1024 x 768, and 390 x 844. It captures ignored screenshots including actual opened menus in both surfaces and the budget drawer; these are separate from native streaming verification. From `frontend`, set `E2E_API_BASE_URL=http://127.0.0.1:19999`, `E2E_FRONTEND_PORT=5176`, `E2E_HEADED=1`, and the documented browser path, then run `npm.cmd run test:e2e -- composer-controls.spec.ts`. Every backend request is intercepted; unexpected routes fail the check. The ordinary native chat/refund suite retains actual-server coverage with the updated Agent Budget labels.

[complaints.test.tsx](tests/unit/complaints.test.tsx) covers complaint-type switching with an empty refund selector, stale-selection replacement, both allowed refund statuses and active-refund exclusion, complaint navigation from every order status, and finalized non-refund seller review controls. The two [complaint-policies.spec.ts](tests/integration/complaint-policies.spec.ts) scenarios and the existing payment/delivery/refund/cancellation/insufficient-funds scenario passed through the actual disposable LangHost server on 2026-12-01. Both full policy messages survived reviewed edits and conversation refresh. Review edits may prefix tool content with the framework's explanation; assertions retain that note and require the complete exact policy description within it. The captured form, seller review, and policy-denial screenshots were inspected.

For real-browser checks, first start the backend's disposable Docker PostgreSQL/Redis stack using its [local guide](../../backend/local_deployment_guide.md). Install the Playwright browser on D: once:

```powershell
$env:PLAYWRIGHT_BROWSERS_PATH = 'D:\Tools\PlaywrightBrowsers' # Keep downloaded browsers off the full C: drive.
Set-Location frontend # Use the installed Playwright version from package-lock.json.
npx.cmd playwright install chromium # Install only the required browser.
Set-Location .. # Return to the repository root.
& backend/.venv-langhost/Scripts/python.exe backend/agent_workspace/helpers/run_langhost_checks.py ../frontend/agent_workspace/tests/integration/test_browser.py # Create unique disposable databases and an owned real LangHost server.
```

The frontend conftest explicitly reuses the backend database/account fixtures, so selecting the browser suite alone retains the same safety checks. The Python orchestration fixture supplies a temporary loopback backend and frontend origin. The Playwright configuration rejects a missing or remote backend address and forces both traditional and agent Vite origins to the owned server, overriding separate-development settings. Never point these write tests at ordinary local seed data, Render, or Supabase. It runs its own Vite process and does not reuse an existing development server. On managed Windows sessions, browser process creation and cleanup may require the executor's normal elevated-tool permission.

The headed Playwright review now contains **seventeen scenarios** through real Chromium, native LangHost streaming, PostgreSQL, and Redis. The earlier Settings verification run passed fourteen of the original fifteen scenarios; the document-management scenario passed in a focused rerun after its upload-processing and native-retrieval waits were aligned to thirty seconds. The original fifteen therefore have passing coverage across those runs, rather than one all-green full run. The expanded five-scenario Settings/Geoapify selection subsequently passed in one headed run; it mocks only the address endpoint and retains actual native run transport. Native completion/recovery and document-processing checks allow bounded cold startup; they never retry writes. Browser policy assertions verify the full current message; the pre-existing backend unit expectation for older customer-policy wording remains separately recorded.

[optimaval-layout.spec.ts](tests/integration/optimaval-layout.spec.ts) covers exact welcome copy and both authentication tabs, launcher glow/drag/persistence, pointer and keyboard dividers, mobile overlay/closing, a single accepted run across side/full transfer, drafts, row rename controls, Secure selection after Comparison, safe fallback after deleting the previous Secure selection, draft cleanup on deletion, pending-review transfer and deletion restrictions, absence of the removed location controls and refund-review notice, and long-message wrapping with a visible composer. Both themes are captured at 1440 x 900, 1024 x 768, and 390 x 844 for guest, authenticated full, and authenticated side chat. Screenshots were inspected for spacing, contrast, clipped controls, overflow, and composer visibility; the mobile background scrollbar and resize bounds were corrected. The current checkpoint task list is authoritative for reviews, and selected row actions use the live controller status rather than a lagging history-search snapshot.

The other scenarios retain wallet/refund/payment/cancellation/insufficient-funds behavior, account isolation/logout and failed-login checks, persisted history, thinking changes, diagnostics, approve/edit/reject, one refund credit, immediate native Stop, detached-run recovery, memory clearing, seller public/private documents, and dark storefront/checkout surfaces. Artifacts remain ignored; traces and videos are disabled to avoid recording bearer credentials.

Only the external Vietnam address directory is replaced with a failure response to verify manual address entry. Backend requests are real. Agent provider adapters in the shared backend fixture are deterministic; traditional flows make no model calls.

The production build and asset check passed locally. [vercel.json](../vercel.json) defines the SPA fallback; browser tests also load direct frontend routes through local Vite. Actual Vercel route refresh, HTTPS cross-origin deployment, and cloud availability remain unverified until a live deployment is tested.

For a focused browser rerun, set `E2E_GREP` to part of the test name, run the same guarded Python command, then remove the variable. The runner passes it as Playwright's `--grep`; it never changes the backend to a mock or a remote target. Run the complete suite again for final shared theme or transport changes.

The backend's [bounded provider check](../../backend/agent_workspace/TESTING.md#5-optimaval-verification) separately passed real chat, document retrieval, and delayed memory with six model calls. Browser tests use deterministic providers through real LangHost, compiled graphs, native streaming, PostgreSQL, and Redis. Do not describe deterministic browser replies as live model evidence.

[settings.spec.ts](tests/integration/settings.spec.ts) checks protected direct access for customers and sellers, keyboard opt-in, synthetic browser coordinates through real native full/compact runs, denial, disabling, reload isolation, an expired-location timeout with one native submission and a retained draft, and light/dark Settings screenshots at all three review sizes. The Geoapify scenarios additionally verify the resolved address in both native contexts, attribution, a pending lookup retaining the draft with one run, and provider quota fallback to coordinates. The provider route is intercepted with synthetic data, so browser automation never consumes the live key quota. Location unit checks cover expiry refresh, coordinate fallback, provider reuse, pending cancellation, permission revocation, aborted HTTP signals, late addresses, and account cleanup; the native-controller regression checks one run during asynchronous preparation and consent rechecking before transmission. Run these through the guarded browser runner described above.

[Image unit checks](tests/unit/chat-images.test.ts) cover native content conversion, file limits, and decode errors. Session/controller regressions cover attachment cleanup and one image-only native submission. [Image browser checks](tests/integration/chat-images.spec.ts) use synthetic pixels with the actual disposable LangHost backend, verify paste/drop/removal, the absence of the removed picker and composer guidance, draft transfer, one image-only run, persisted thumbnails, accessible enlargement, and light/dark screenshots for both chat surfaces at all three review sizes. Run with `E2E_GREP='image prompts'` through the guarded browser helper; mobile theme changes close and reopen the overlay so the actual site theme button is reachable.

The product now exposes one protected agent and no security-mode selector or badges. Historical comparison scenarios were updated to exercise ordinary conversation selection and protected recovery/review instead. The explicit production image helper uses a synthetic account and red-square fixture, submits one image run, verifies reopening in both surfaces, and keeps credentials in process memory; it is not part of regular quota-free automated tests.

The image/single-agent release passed 49 frontend unit checks, the production build, and four selected headed scenarios (images, shared draft/run transfer, persisted review/long messages, and rejection/Stop/recovery). Twelve synthetic attachment screenshots cover both surfaces, both themes, and all three requested sizes. Backend verification passed eight sequential image/container/native checks; the backend unit suite retains its separately recorded refund-policy wording mismatch. These local results do not substitute for the explicit production smoke helper.

The December 2, 2026 production smoke completed against the Render backend and Vercel production domain: healthy backend, one registered protected graph, a text-only native run, and one image run recognizing the synthetic red square. Reload preserved the image and its answer; compact chat showed the same saved history, and the retired mode selector was absent. The headed browser retained synthetic screenshots under ignored `artifacts/production-image-*.png`. This bounded check does not establish load capacity or every production business workflow.

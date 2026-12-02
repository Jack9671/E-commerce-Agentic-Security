# Frontend map

**Table of Contents**

- 1. Current state
- 2. Route frontend work
- 3. Maintain this workspace

## 1. Current state

Follow the [root guidance](../../AGENTS.md). The React/Vite storefront calls 32 traditional endpoints; **Optimaval** uses native LangHost conversations plus eight protected management endpoints. PostgreSQL is authoritative for business records, conversations, memory, and document text. Shared theme variables preserve the cream/burgundy design in light and dark modes. Local browser integration is verified. The Vercel frontend and Render backend are deployed; public health and browser cross-origin connectivity have been checked separately from authenticated feature checks.

| Source | Responsibility |
| --- | --- |
| [src/main.tsx](../src/main.tsx), [src/App.tsx](../src/App.tsx) | React bootstrap and page routing |
| [src/lib/api.ts](../src/lib/api.ts) | Typed fetch functions, bearer token, public origin, stale-session/401 handling |
| [src/context/StoreContext.tsx](../src/context/StoreContext.tsx) | Verified account restoration, role-scoped records, focus refresh, async mutations, cart draft |
| [src/types/index.ts](../src/types/index.ts), [src/lib/money.ts](../src/lib/money.ts) | Wire types and decimal strings with integer-hundredths browser arithmetic |
| [src/pages/ProductsPage.tsx](../src/pages/ProductsPage.tsx) | Server catalog filters, pagination, store search, fresh detail reads |
| [src/components/CheckoutModal.tsx](../src/components/CheckoutModal.tsx) | Pending-order creation, confirmed total, separate wallet payment, failure recovery |
| [src/components/AddressBookModal.tsx](../src/components/AddressBookModal.tsx) | Owned address CRUD and explicit default changes |
| [src/pages/OrdersPage.tsx](../src/pages/OrdersPage.tsx), [src/pages/Complaints.tsx](../src/pages/Complaints.tsx) | Customer history, detail reads, payment/cancellation, complaint forms |
| [src/pages/SellerPage.tsx](../src/pages/SellerPage.tsx) | Independent seller datasets, inventory, fulfillment, complaint review, actual refunds |
| [src/hooks/useAction.ts](../src/hooks/useAction.ts) | In-flight submission guard and retained failure feedback |
| [src/pages/OptimavalPage.tsx](../src/pages/OptimavalPage.tsx), [src/optimaval.css](../src/optimaval.css) | Chat/history/review, three memory cards, seller documents, and responsive workspace |
| [src/context/OptimavalContext.tsx](../src/context/OptimavalContext.tsx), [OptimavalLayout.tsx](../src/components/OptimavalLayout.tsx) | One lazy account-scoped controller, movable launcher, resizable full/compact chat, and shared single-agent side panel |
| [src/lib/chatImages.ts](../src/lib/chatImages.ts), [ChatImageHistory.tsx](../src/components/ChatImageHistory.tsx) | Shared image preparation and accessible saved-image viewer; inline images persist in owned conversation checkpoints |
| [src/hooks/useAgentLocation.ts](../src/hooks/useAgentLocation.ts), [SettingsPage.tsx](../src/pages/SettingsPage.tsx) | Account-menu Settings switch, explicit browser permission, session-only consent, awaited expiry refresh, Geoapify address lookup with coordinate fallback, and immediate revocation |
| [src/hooks/useAgentChat.ts](../src/hooks/useAgentChat.ts), [src/lib/optimaval.ts](../src/lib/optimaval.ts) | Official native client, accepted-run streaming/rejoin/Stop, exact interrupt IDs, metadata and history pagination |
| [src/lib/chatHistory.ts](../src/lib/chatHistory.ts) | Stable tool-call identity for saved/live presentation; older duplicate completion records collapse without hiding distinct executions |
| [src/components/OptimavalDiagnostics.tsx](../src/components/OptimavalDiagnostics.tsx), [OptimavalShared.tsx](../src/components/OptimavalShared.tsx) | Mounted-only usage polling, distinct metrics, confirmation dialogs and drawer focus |
| [src/context/ThemeContext.tsx](../src/context/ThemeContext.tsx), [index.html](../index.html), [src/index.css](../src/index.css) | One saved light/dark preference, pre-render bootstrap, and site-wide semantic colors |
| [vercel.json](../vercel.json), [vite.config.ts](../vite.config.ts), [.env.example](../.env.example) | SPA rewrite and public backend origin; production rejects localhost |

Only the access token is stored in sessionStorage. Layout widths and launcher position are non-private local preferences. Location and unsent text/image drafts stay in session memory. Image paste and drop support four JPEG/PNG/WebP files up to five MiB each; submitted images persist in the owned conversation. Both composers show the selected reasoning level beside Send, without an external label. The shared [ReasoningSelect](../src/components/ReasoningSelect.tsx) opens a DOM listbox with Reasoning above centered Off/Low/High/Max choices, avoiding native optgroup indentation. The closed trigger shows the selected level and a current-level tooltip. Content sizing fits labels without a fixed pixel width. Arrow/Home/End navigation explores choices, Enter/Space commits, and Escape, Tab, blur, or an outside click closes the menu. The full-page composer also opens Agent Budget; its existing metrics and mounted-only polling are unchanged. The composer has no attachment picker, image-guidance text, or Optimaval/keyboard-hint footer. Running feedback appears once inside the conversation; the composer status is reserved for pending review. Account and explicit conversation changes invalidate pending file reads. [Location client](../src/lib/location.ts) uses the configured agent origin without loading the native SDK. Settings discloses sending opted-in coordinates to Geoapify; both chat surfaces display provider attribution for resolved locations. No lookup starts on page open. `VITE_AGENT_API_BASE_URL` optionally selects a separate local agent origin and defaults to the main origin. Welcome actions open the requested login/register tab and retain chat-origin navigation. Cart draft, address-directory cache, and appearance preference may be browser-owned; old mock authority keys are not read. Optimaval resets private feature state on account changes, uses server-saved display history rather than summarized model messages, restores reviews from current checkpoint tasks before legacy thread summaries, derives selected-row restrictions from live run/review state, and never automatically retries an uncertain write. An immediate Stop waits for the native run acknowledgement before cancelling; unknown acceptance remains recoverable. Every conversation uses the protected graph; there is no mode selector or policy label in the UI. Refund review remains mandatory. Memory clears whole types only. Seller management retains metadata and searchable text without original-file downloads. See [README chapter 6](../README.md#6-use-optimaval).

Seller identifiers come from the backend. New customers receive 10000000.00 VND; existing balances remain unchanged. Creating an order reserves stock; customer payment spends the wallet. Paid cancellation and approved refunds credit the stored total once, including shipping.

Complaint eligibility is type-specific: refunds accept owned delivered/delivered_complaint orders without a known pending/approved refund; delivery/other types accept any owned order. Type controls remain visible with no eligible orders, and switching revalidates the selected order. Every order exposes complaint navigation. Sellers may review non-refunds repeatedly; refund review controls remain pending-only. Optimaval retains the full POL-RF denial in its saved Action result details. Backend transactions remain authoritative; see [refund rules](../../backend/agent_workspace/memory/data_and_security.md).

Existing canonical customer/seller addresses at `market-demo.local` are accepted by backend login after their stored credentials have been explicitly prepared as Argon2 hashes. Fresh local setup prepares every seed account and keeps canonical emails; synthetic passwords follow `default_<account_id>`. Registration continues to reject reserved email domains. The shared account dialog requires no frontend-only authentication exception.

## 2. Route frontend work

| Task | Starting point |
| --- | --- |
| Add a frontend feature | [README](../README.md), then the matching page/component and shared context |
| Connect a backend feature | [Contract pointer](../../backend/fastapi/api_contract_doc), [backend map](../../backend/agent_workspace/AGENTS.md), then the relevant source; confirm the interface and update affected contract passages when behavior changes |
| Add or run frontend checks | [Testing guide](TESTING.md) |
| Update onboarding memory | This map, then a focused topic note only when implemented features justify one |

Example: for a refund change, inspect the complaint page, seller review UI, typed client, and [backend API note](../../backend/agent_workspace/memory/agent_server.md). The selected native contract tab is Version 2.2 with revised passages in red; it documents refund-only eligibility, repeated non-refund reviews, and the selected absence of payment-proof checks. Source response models remain the executable contract.

## 3. Maintain this workspace

- Keep all future agent-written frontend tests here, including permanent regression tests. Follow [TESTING.md](TESTING.md).
- After verified implementation, add a source map identifying UI entry points, feature ownership, configuration, interfaces, and relevant test locations.
- Introduce a `memory` topic note only when detail would make this map too long. Link every note from this map and link its claims to source.
- Consolidate changed facts in place, remove stale descriptions, and update both maps for shared contracts. Follow the root memory rules; never add secrets, personal data, full logs, or temporary task status.
- Keep disposable outputs under ignored `artifacts` and reusable tests/fixtures visible to Git.

# About Project

**An e-commerce application that combines a conventional storefront with an AI assistant for shopping, styling, and customer service.** The project explores how an agent can act on real business data while keeping identity, financial rules, and human approval under application control.

**Architecture**

| Layer | Technology and responsibility |
| --- | --- |
| Frontend | React 19, TypeScript, Vite; storefront and shared full-page/compact chat; hosted on Vercel |
| Agent team | Python, LangChain, LangGraph, DeepSeek; graphs, tools, middleware, memory, and agent management APIs in `backend/agent` |
| Traditional API team | FastAPI, Pydantic, PostgreSQL adapters; independent commerce implementation in `backend/fastapi` |
| Shared runtime | One LangHost service on Render composes native conversation/run APIs and custom FastAPI routes |
| Data | Centralized PostgreSQL business schema, separate conversation storage, PostgreSQL-backed memory/search, and Redis-compatible runtime coordination |

The two backend teams develop through separate packages and public bootstrap interfaces. They share the business schema and deploy together; neither imports the other team's implementation.

**Engineering depth**

- **Server-bound identity:** bearer authentication supplies the acting account; PostgreSQL row-level security and restricted readers constrain agent database access.
- **Transactional financial operations:** ownership checks, row locking, and uniqueness constraints protect wallet credits when traditional endpoints and agent tools compete to refund the same order.
- **Multimodal interaction:** image-aware prompts share one streaming controller across compact and full-page chat, with owned image history and server-side file validation.
- **Durable agent execution:** checkpointed conversations preserve tool-review interrupts, support Stop/recovery, and reconnect streams without blindly resubmitting writes.
- **Layered controls:** role-scoped skills, policy checks, text redaction, token budgets, and concurrency leases are enforced around agent execution rather than relying only on prompts.
- **Test isolation:** disposable local databases and deterministic provider adapters exercise native streaming and commerce flows; bounded live-provider checks are recorded separately.

**Project status**

The frontend and combined backend are deployed. Public health and browser cross-origin connectivity have been verified; deployment availability and individual business workflows require their own checks. Render's free service can sleep.

**Explore the code:** [backend architecture and setup](backend/README.md) | [frontend workflow](frontend/README.md) | [backend testing](backend/agent_workspace/TESTING.md) | [frontend testing](frontend/agent_workspace/TESTING.md)

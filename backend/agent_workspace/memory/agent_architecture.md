# Agent architecture

**Table of Contents**

- 1. Entry points and shared contracts
- 2. Middleware assembly
- 3. Models and skills

## 1. Entry points and shared contracts

The application has one protected agent: [`agent_with_security_control`](../../agent/src/agent/agent_with_security_control.py). Its native graph identifier remains unchanged for saved-conversation compatibility. [The server factory](../../agent/src/agent/server.py) exports only `secure_agent`; the former comparison module and registration have been removed, without a compatibility alias. The independent agent package imports no traditional implementation or root composition file.

The secure export is a `BudgetedGraph`; deployed factories yield its native compiled topology while holding account and whole-run lease scopes around actual execution. Introspection does not acquire a lease. Preserve these boundaries when changing invocation or cancellation behavior.

[`MyAgentState`](../../agent/src/agent/_internal/schema/my_agent_state.py) separates model messages from private display history and diagnostics. Stable message identifiers merge history without duplicates. Old text-only checkpoints remain readable; image messages add private display attachments. [`AgentRunOptions`](../../agent/src/agent/_internal/schema/trusted_context.py) permits timezone, optional location, and thinking preferences. Authentication supplies account and role; callers cannot disable controls.

Example: a refund request supplies an order ID and description; the acting customer comes from authenticated runtime context.

## 2. Middleware assembly

The graph assembles image validation, observation, role scope, action budgets, observed summarization, filesystem and skill disclosure, user context, protected search, redacted reflection, mandatory human review, business policy, and personal-text redaction. Use the entry module as the authority for exact hook and wrapper ordering.

Both refund tools always pause for per-call human review. Business policy checks the final reviewed arguments. Traditional refund forms do not create graph runs or review interrupts. Secure-only operation retains the complete role, policy, redaction, budget, and execution-lease layers; product labels simply call the assistant Optimaval.

[`observability.py`](../../agent/src/agent/_internal/observability.py) records answer, summary, and tool measurements without reasoning or raw image bytes in diagnostics. Actual provider usage remains distinct from estimates. [`images.py`](../../agent/src/agent/_internal/images.py) owns inline image validation and conservative token estimates. Reflection replaces image blocks with placeholders; text redaction preserves encoded pixels and does not perform visual redaction. See [the agent interface note](agent_server.md) for limits and persistence.

## 3. Models and skills

[`model.py`](../../agent/src/agent/_internal/model.py) owns cached DeepSeek Flash clients, off/low/high/max thinking, streaming usage, reasoning replay across tool calls, and the complete provider request-size guard. The shared nonstreaming client supplies summaries and reflection. [`UserContextEngineer`](../../agent/src/agent/_internal/custom_middlewares/user_context_engineer/user_context_engineer.py) applies trusted context and selects the answering model.

The entry point dynamically imports tools from the hyphenated customer and seller skill folders. Preserve their string-based paths when moving files; read each skill's instructions and implementation for behavior changes. The search toolkit supports Internet, protected SQL, account memory, and uploaded-document retrieval. Follow [data and security](data_and_security.md) when changing these dependencies.

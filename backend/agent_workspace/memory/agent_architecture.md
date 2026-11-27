# Agent architecture

**Table of Contents**

- 1. Entry points and shared contracts
- 2. Middleware assembly
- 3. Models and skills

## 1. Entry points and shared contracts

Read the [backend map](../AGENTS.md) for source routing. Imports use the `agent` package with `backend/src` on Python's module search path. The entry modules export [`agent_with_security_control`](../../src/agent/agent_with_security_control.py) and [`agent_without_security_control`](../../src/agent/agent_without_security_control.py); old `graphs` imports and `graph_*` entry names have been replaced. Existing trace run names still say "graph".

The secure export is a [`BudgetedGraph`](../../src/agent/_internal/custom_middlewares/agent_action_budget/agent_action_budget.py) wrapper. Its `builder.compile` and `with_config` preserve budget wrapping; `invoke` and `stream` own the run lease boundary. Preserve this boundary when changing invocation behavior. The comparison export is a compiled LangGraph state graph. [Agent Server factories](../../src/agent/server.py) yield native compiled graphs, with asynchronous whole-run lease/account scopes held by the factory rather than exporting the synchronous wrapper to the server. Introspection does not acquire a lease.

[`MyAgentState`](../../src/agent/_internal/schema/my_agent_state.py) extends the agent state with messages merged through `add_messages`. [`MyAgentContext`](../../src/agent/_internal/schema/context.py) keeps trusted per-run data outside checkpointed state: account ID, customer/seller role, memory/review/budget flags, timezone, optional location value, and optional thinking mode. Direct local callers must supply trusted identity; a model-generated account argument is not a substitute. Deployed runs expose only [AgentRunOptions](../../src/agent/_internal/schema/trusted_context.py); the factory binds authenticated account/role and fixed graph budget mode in a task-local internal context. Middleware and tools resolve it through `trusted_context`. See [Agent Server and API](agent_server.md) for authentication, ownership, and lifecycle rules.

Example: for a refund request, the customer ID comes from runtime context; the tool takes an order ID and description.

## 2. Middleware assembly

Use the two entry modules as the authority for exact order and settings. The following lists describe assembly order, not a claim that every hook runs sequentially in this order.

| Variant | Assembly |
| --- | --- |
| Secure | Role scope; four action-budget components; summarization; filesystem; skills; user context; secure search toolkit; redacted runtime reflection; human review; business policy; personal-data redaction |
| Nonsecure comparison | Summarization; filesystem; skills; user context; backend-login search toolkit; unredacted runtime reflection; human review; disabled role scope; disabled business policy; disabled personal-data redaction |

Both variants use a skills-root filesystem backend and expose only `read_file` from its filesystem tools. Skill tools are disclosed after the skill is read. Secure skill advertising is controlled by role enforcement; the comparison variant advertises both roles.

Human-in-the-loop review applies to `request_customer_refund` and `approve_customer_refund_complaint` only when the trusted review flag is explicitly true, in either variant. Review supports approve/edit/reject decisions. In secure assembly, business policy follows review so it checks the final proposed arguments.

Secure budgets are conditional on the trusted budget flag. Their [implementation](../../src/agent/_internal/custom_middlewares/agent_action_budget/) separates per-invocation model/tool limits from account token windows and whole-run concurrency. The nonsecure entry does not install this budget bundle. See [data and security](data_and_security.md) for storage boundaries.

Summarization is shared; the secure variant supplies a budget-aware summarizer. Runtime long-term memory is enabled in both constructions but can be disabled per run. It is distinct from these repository Markdown notes.

## 3. Models and skills

[`model.py`](../../src/agent/_internal/model.py) owns `get_answer_model`, cached clients, thinking modes `off/low/high/max`, and reasoning-content replay across tool calls. The current source selects DeepSeek; recheck provider/model settings before changing them. [`UserContextEngineer`](../../src/agent/_internal/custom_middlewares/user_context_engineer/user_context_engineer.py) applies trusted user/time/location context and selects the answering model.

Both entry points dynamically import tools from the hyphenated [customer skill](../../src/agent/_internal/skills/customer/submit-refund-complaint/) and [seller skill](../../src/agent/_internal/skills/seller/resolve-refund-complaint/). Preserve string-based import paths when moving them. Each skill has a `SKILL.md` and a `tools.py`; read both for a skill behavior change.

The [search toolkit](../../src/agent/_internal/custom_middlewares/search_toolkit/) registers internet, SQL database, runtime-memory, and uploaded-document search. Follow its data dependencies in [data and security](data_and_security.md) only when the task touches retrieval or persistence.

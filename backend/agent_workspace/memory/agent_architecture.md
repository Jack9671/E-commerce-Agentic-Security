# Agent architecture

**Table of Contents**

- 1. Entry points and shared contracts
- 2. Middleware assembly
- 3. Models and skills

## 1. Entry points and shared contracts

Read the [backend map](../AGENTS.md) for source routing. Imports use the `agent` package from the independently installed `backend/agent` distribution. The agent package has no imports of traditional or runtime implementations. The entry modules export [`agent_with_security_control`](../../agent/src/agent/agent_with_security_control.py) and [`agent_without_security_control`](../../agent/src/agent/agent_without_security_control.py); old `graphs` imports and `graph_*` entry names have been replaced. Existing trace run names still say "graph".

The secure export is a [`BudgetedGraph`](../../agent/src/agent/_internal/custom_middlewares/agent_action_budget/agent_action_budget.py) wrapper. Its `builder.compile` and `with_config` preserve budget wrapping; `invoke` and `stream` own the run lease boundary. Preserve this boundary when changing invocation behavior. The comparison export is a compiled LangGraph state graph. [Agent Server factories](../../agent/src/agent/server.py) yield native compiled graphs, with asynchronous whole-run lease/account scopes held by the factory rather than exporting the synchronous wrapper to the server. Introspection does not acquire a lease.

[`MyAgentState`](../../agent/src/agent/_internal/schema/my_agent_state.py) keeps the model's reduced messages separate from private `display_history`, `diagnostics`, and `memory_generation` channels. History merges by message ID; diagnostic reducers merge parallel tool records by call ID. Older checkpoints remain readable without these optional fields. [`MyAgentContext`](../../agent/src/agent/_internal/schema/context.py) contains trusted account ID, customer/seller role, timezone, optional location, and thinking mode. Memory, review, and budget switches were removed. Graph construction enables memory and refund review in both variants, and installs budgets only in Secure. Deployed [AgentRunOptions](../../agent/src/agent/_internal/schema/trusted_context.py) accepts only timezone, optional location, and thinking; authentication supplies identity. Direct local callers must supply trusted identity. See [Agent Server and API](agent_server.md) for ownership and lifecycle rules.

Example: for a refund request, the customer ID comes from runtime context; the tool takes an order ID and description.

## 2. Middleware assembly

Use the two entry modules as the authority for exact order and settings. The following lists describe assembly order, not a claim that every hook runs sequentially in this order.

| Variant | Assembly |
| --- | --- |
| Secure | Observation; role scope; four action-budget components; observed summarization; filesystem; skills; user context; secure search toolkit; redacted reflection; mandatory human review; business policy; personal-data redaction |
| Nonsecure comparison | Observation; observed summarization; filesystem; skills; user context; backend-login search toolkit; unredacted reflection; mandatory human review; disabled role scope; disabled business policy; disabled personal-data redaction |

Both variants use a skills-root filesystem backend and expose only `read_file` from its filesystem tools. Skill tools are disclosed after the skill is read. Secure skill advertising is controlled by role enforcement; the comparison variant advertises both roles.

Human-in-the-loop review always applies to `request_customer_refund` and `approve_customer_refund_complaint` in both variants. The installed middleware uses per-call interrupt IDs and approve/edit/reject decisions. Secure business policy follows review and checks the final edited arguments. Traditional form endpoints do not create review interrupts.

The Secure [budget implementation](../../agent/src/agent/_internal/custom_middlewares/agent_action_budget/) always separates per-invocation model/tool limits from account token windows and whole-run concurrency. The comparison entry omits this bundle. The server factories retain execution-aware leases and cached graph construction; inspection acquires no lease.

[`observability.py`](../../agent/src/agent/_internal/observability.py) observes sync/async answers, summaries, tools, and final prepared context. Measurements use supported model commands and hook updates; ContextVars are scoped inside a node because sibling graph tasks do not inherit their changes. Provider usage and estimates remain distinct. The Secure summarizer charges the account allowance; Comparison observes usage without quota writes. Delayed reflection and embeddings are separate from this allowance. Runtime memory is always enabled in both constructions and is distinct from these repository Markdown notes.

## 3. Models and skills

[`model.py`](../../agent/src/agent/_internal/model.py) owns cached `get_answer_model` clients, `off/low/high/max`, visible answer streaming with usage, and reasoning-content replay across tool calls. The shared nonstreaming `llm` keeps summaries and reflection nonthinking. [`UserContextEngineer`](../../agent/src/agent/_internal/custom_middlewares/user_context_engineer/user_context_engineer.py) applies trusted context, selects the answering model, and records the final model-input estimate.

Both entry points dynamically import tools from the hyphenated [customer skill](../../agent/src/agent/_internal/skills/customer/submit-refund-complaint/) and [seller skill](../../agent/src/agent/_internal/skills/seller/resolve-refund-complaint/). Preserve string-based import paths when moving them. Each skill has a `SKILL.md` and a `tools.py`; read both for a skill behavior change.

The [search toolkit](../../agent/src/agent/_internal/custom_middlewares/search_toolkit/) registers internet, SQL database, runtime-memory, and uploaded-document search. Follow its data dependencies in [data and security](data_and_security.md) only when the task touches retrieval or persistence.

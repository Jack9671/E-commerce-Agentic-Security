"""Export compiled graphs through Agent Server's execution-aware factories."""  # Preserve whole-run budget ownership without a custom graph protocol.

from collections.abc import AsyncIterator  # Type asynchronous graph factory lifetimes.
import asyncio  # Compile and load filesystem-backed skills outside the event loop.
from contextlib import asynccontextmanager  # Release invocation resources on every execution exit.
from functools import lru_cache  # Compile each graph topology once per process.
from typing import Any, cast  # Type trusted account details and internal context.
from langchain_core.runnables import RunnableConfig  # Read the server-supplied checkpoint thread ID.
from langgraph.graph.state import CompiledStateGraph  # Yield the native graph type expected by the server.
from langgraph_sdk.runtime import ServerRuntime  # Distinguish execution from state and schema inspection.
from agent._internal.schema.context import MyAgentContext  # Preserve internal trusted context fields.
from agent._internal.schema.trusted_context import AgentRunOptions, active_context  # Expose only safe public preferences.
from agent._internal.custom_middlewares.agent_action_budget.token_budget.token_budget import bind_budget_account, reset_budget_account  # Bind summary accounting to the authenticated account.
from agent_services.langhost_compat import run_options  # Support public preferences missing from the older Agent Server factory runtime.


@lru_cache(maxsize=2)  # Reuse compiled graphs without rebinding private server configuration.
def server_graph(secure: bool) -> CompiledStateGraph:  # Keep one public topology per variant.
    if secure:  # Preserve the original secure middleware instances and budgets.
        from agent.agent_with_security_control import _action_budget, _build_secure_graph  # Import provider clients only when loading the graph.
        return _build_secure_graph(_action_budget, context_schema=AgentRunOptions)  # Let the server inject its checkpointer and store.
    from agent.agent_without_security_control import _build_nonsecure_graph  # Keep comparison assembly distinct.
    return _build_nonsecure_graph(context_schema=AgentRunOptions)  # Preserve deliberately disabled comparison controls.


@asynccontextmanager  # Share identity binding between both graph factories.
async def execution_scope(config: RunnableConfig, runtime: ServerRuntime, secure: bool) -> AsyncIterator[None]:  # Bind only actual graph execution.
    execution: Any = runtime.execution_runtime  # Introspection has no execution context or lease.
    if execution is None:  # Leave schema and state operations resource-free.
        yield  # Yield the same graph topology without admitting a run.
        return  # Skip all execution-only cleanup.
    user: Any = runtime.ensure_user()  # Require the authenticated account supplied by the auth hook.
    public_options: Any = execution.context if execution.context is not None else run_options.get()  # Prefer the native runtime context when supplied.
    options: AgentRunOptions = AgentRunOptions.model_validate(public_options or {})  # Reject identity and budget overrides in public context.
    role: Any = user["role"] if "role" in user else None  # Read custom fields through Agent Server's user mapping.
    if role not in ("customer", "seller") or int(user.identity) <= 0:  # Reject identities outside the application account contract.
        raise PermissionError("An authenticated application account is required.")  # Fail before any model or tool call.
    context: MyAgentContext = cast(MyAgentContext, {**options.model_dump(), "user_id": int(user.identity), "role": role})  # Fix identity while graph construction controls capabilities.
    context_scope: Any = active_context.set(context)  # Propagate authenticated identity to all hooks and tool threads.
    budget_scope: Any = bind_budget_account(context["user_id"], secure)  # Give summarization the same account and mode.
    try:  # Clear task-local scopes on success, failure, cancellation, or review interruption.
        if secure:  # Admit only the budgeted variant.
            from agent.agent_with_security_control import _action_budget  # Reuse the graph's four budget components.
            thread_id: Any = config.get("configurable", {}).get("thread_id")  # Read the server's checkpoint identity.
            async with _action_budget.concurrency.arun(context["user_id"], str(thread_id) if thread_id is not None else None):  # Hold one lease through the complete run.
                yield  # Let Agent Server execute the native compiled graph.
        else:  # Preserve the comparison variant's unbudgeted execution.
            yield  # Keep authentication while omitting the intended security controls.
    finally:  # Prevent identity from leaking into later work.
        reset_budget_account(budget_scope)  # End summary accounting scope.
        active_context.reset(context_scope)  # End authenticated invocation scope.


@asynccontextmanager  # Register this factory as the secure graph entry point.
async def secure_agent(config: RunnableConfig, runtime: ServerRuntime) -> AsyncIterator[CompiledStateGraph]:  # Keep execution and inspection topology identical.
    graph: CompiledStateGraph = await asyncio.to_thread(server_graph, True)  # Keep first-use imports and compilation off the event loop.
    async with execution_scope(config, runtime, True):  # Hold the execution lease only for runs.
        yield graph  # Agent Server owns streaming and checkpoint injection.


@asynccontextmanager  # Register this factory as the comparison graph entry point.
async def comparison_agent(config: RunnableConfig, runtime: ServerRuntime) -> AsyncIterator[CompiledStateGraph]:  # Expose the same public preference schema.
    graph: CompiledStateGraph = await asyncio.to_thread(server_graph, False)  # Keep first-use imports and compilation off the event loop.
    async with execution_scope(config, runtime, False):  # Bind authenticated identity without action budgets.
        yield graph  # Preserve the standard Agent Server interface.

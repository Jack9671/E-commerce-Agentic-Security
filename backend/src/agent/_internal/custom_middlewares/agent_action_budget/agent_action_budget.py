from agent._internal.schema.trusted_context import trusted_context  # Resolve authenticated server context or trusted local context.
"""Group secure graph limits and guard complete graph invocations."""  # Keep action-budget assembly inside the graph package.

from collections.abc import Iterator  # Type synchronous graph streams.
from contextlib import closing, nullcontext  # Close streams and bypass leases for Experiment.
from typing import Any  # Delegate the compiled graph's existing interface.

from langchain.agents.middleware import AgentMiddleware, ModelCallLimitMiddleware, ToolCallLimitMiddleware  # Keep built-in call caps in this bundle.
from langchain.agents.middleware.types import hook_config  # Preserve built-in jump metadata on conditional hooks.
from langchain_core.runnables import RunnableConfig  # Read a trusted checkpoint thread ID.
from langgraph.runtime import Runtime  # Type built-in limiter hooks.

from agent._internal.custom_middlewares.agent_action_budget.agent_concurrency.agent_concurrency import AgentConcurrencyLimitMiddleware  # Limit whole runs.
from agent._internal.custom_middlewares.agent_action_budget.token_budget.token_budget import TokenBudgetMiddleware, bind_budget_account, reset_budget_account  # Meter account tokens.
from agent._internal.schema.context import MyAgentContext  # Type trusted graph context.


def _trusted_account(context: MyAgentContext | None) -> int:  # Reject an unscoped budgeted graph call.
    if context is None:  # A secure run always needs the caller's account.
        raise ValueError("Graph invocation context is required.")  # Fail before using model or database tools.
    account_id: object = context.get("user_id")  # Read trusted application context, never model arguments.
    if not isinstance(account_id, int) or isinstance(account_id, bool) or account_id <= 0:  # Require a real positive account ID.
        raise ValueError("A valid account ID is required for the secure graph.")  # Avoid charging an anonymous bucket.
    return account_id  # Return the validated account identity.


def _budget_enabled(context: MyAgentContext | None) -> bool:  # Require a real trusted flag before running either graph mode.
    value: object = context.get("agent_action_budget_middleware_enabled") if context is not None else None  # Read only invocation context.
    if type(value) is not bool:  # Reject missing values and string lookalikes.
        raise ValueError("Graph context requires a boolean action-budget setting.")  # Fail before a model or tool call.
    return value  # Select the enabled or disabled budget path.


def _thread_id(config: RunnableConfig | None) -> str | None:  # Identify a durable conversation when available.
    if config is None:  # Direct graph calls may have no checkpoint.
        return None  # Still enforce account and global limits.
    value: Any = config.get("configurable", {}).get("thread_id")  # Read the caller's trusted checkpoint key.
    return str(value) if value is not None else None  # Compare active runs of the same conversation.


class _ConditionalModelCallLimitMiddleware(ModelCallLimitMiddleware):  # Keep LangChain's model cap behind the trusted flag.
    @hook_config(can_jump_to=["end"])  # Retain the built-in end-of-run jump.
    def before_model(self, state: Any, runtime: Runtime[MyAgentContext]) -> dict[str, Any] | None:  # Check the cap when enabled.
        if trusted_context(runtime.context)["agent_action_budget_middleware_enabled"] is False:  # Experiment has no model-call cap.
            return None  # Leave its state untouched.
        return super().before_model(state, runtime)  # Preserve LangChain's ten-call decision.

    def after_model(self, state: Any, runtime: Runtime[MyAgentContext]) -> dict[str, Any] | None:  # Count a completed model call when enabled.
        if trusted_context(runtime.context)["agent_action_budget_middleware_enabled"] is False:  # Experiment has no model-call counter.
            return None  # Leave its state untouched.
        return super().after_model(state, runtime)  # Preserve LangChain's counter update.


class _ConditionalToolCallLimitMiddleware(ToolCallLimitMiddleware):  # Keep LangChain's tool cap behind the trusted flag.
    @hook_config(can_jump_to=["end"])  # Retain the built-in end-of-run jump.
    def after_model(self, state: Any, runtime: Runtime[MyAgentContext]) -> dict[str, Any] | None:  # Count proposed tool calls when enabled.
        if trusted_context(runtime.context)["agent_action_budget_middleware_enabled"] is False:  # Experiment has no tool-call cap.
            return None  # Leave its state untouched.
        return super().after_model(state, runtime)  # Preserve LangChain's ten-call decision.


class AgentActionBudgetMiddleware:  # Assemble four flat middleware instances for every secure run.
    def __init__(self) -> None:  # Preserve the existing ten-call limits.
        self.token_budget: TokenBudgetMiddleware = TokenBudgetMiddleware()  # Charge one account's five-minute window.
        self.concurrency: AgentConcurrencyLimitMiddleware = AgentConcurrencyLimitMiddleware()  # Hold whole-run slots.
        self.model_calls: ModelCallLimitMiddleware = _ConditionalModelCallLimitMiddleware(run_limit=10, exit_behavior="end")  # End after ten enabled model calls.
        self.tool_calls: ToolCallLimitMiddleware = _ConditionalToolCallLimitMiddleware(run_limit=10, exit_behavior="continue")  # Continue after ten enabled tool calls.

    def __iter__(self) -> Iterator[AgentMiddleware]:  # Expand the bundle in create_agent's flat list.
        yield self.concurrency  # Verify the graph wrapper owns a run lease.
        yield self.token_budget  # Meter answering model calls.
        yield self.model_calls  # Retain the existing model-call cap.
        yield self.tool_calls  # Retain the existing tool-call cap.


class BudgetedBuilder:  # Preserve Agent Chat's checkpoint compilation path.
    def __init__(self, builder: Any, budget: AgentActionBudgetMiddleware) -> None:  # Keep the original LangGraph builder.
        self._builder: Any = builder  # Delegate normal compilation.
        self._budget: AgentActionBudgetMiddleware = budget  # Wrap the compiled result too.

    def compile(self, *args: Any, **kwargs: Any) -> "BudgetedGraph":  # Reapply the run guard after adding a checkpointer.
        compiled: Any = self._builder.compile(*args, **kwargs)  # Build the requested checkpointed graph.
        return BudgetedGraph(compiled, self._budget)  # Keep token and concurrency limits on checkpointed secure runs.

    def __getattr__(self, name: str) -> Any:  # Preserve other builder inspection methods.
        return getattr(self._builder, name)  # Delegate without duplicating LangGraph internals.


class BudgetedGraph:  # Give the secure graph a guaranteed whole-run release boundary.
    def __init__(self, graph: Any, budget: AgentActionBudgetMiddleware) -> None:  # Keep the compiled graph and its limiters together.
        self._graph: Any = graph  # Preserve the normal graph implementation.
        self._budget: AgentActionBudgetMiddleware = budget  # Use the same middleware instances as create_agent.

    @property  # Preserve the caller's existing graph.builder.compile(checkpointer=...) call.
    def builder(self) -> BudgetedBuilder:  # Return a builder that cannot drop the budget wrapper.
        return BudgetedBuilder(self._graph.builder, self._budget)  # Rewrap a newly compiled graph.

    def invoke(self, input: Any, config: RunnableConfig | None = None, *, context: MyAgentContext | None = None, **kwargs: Any) -> Any:  # Run one complete secure graph invocation.
        account_id: int = _trusted_account(context)  # Validate identity before acquiring a slot.
        enabled: bool = _budget_enabled(context)  # Select all four limits from the trusted invocation flag.
        scope: Any = bind_budget_account(account_id, enabled)  # Give summaries the same account and mode.
        try:  # Release the account scope on every exit.
            with self._budget.concurrency.run(account_id, _thread_id(config)) if enabled else nullcontext():  # Hold a slot only for enabled runs.
                return self._graph.invoke(input, config=config, context=context, **kwargs)  # Preserve graph semantics and interrupts.
        finally:  # Prevent context from leaking into the next session.
            reset_budget_account(scope)  # Clear the summary-account scope.

    def stream(self, input: Any, config: RunnableConfig | None = None, *, context: MyAgentContext | None = None, **kwargs: Any) -> Iterator[Any]:  # Stream one complete secure graph invocation.
        account_id: int = _trusted_account(context)  # Validate identity before starting the generator.
        enabled: bool = _budget_enabled(context)  # Select all four limits from the trusted invocation flag.
        scope: Any = bind_budget_account(account_id, enabled)  # Give summaries the same account and mode.
        try:  # Release all resources when the stream ends or is closed early.
            with self._budget.concurrency.run(account_id, _thread_id(config)) if enabled else nullcontext():  # Keep a slot only for enabled runs.
                with closing(self._graph.stream(input, config=config, context=context, **kwargs)) as parts:  # Close an unfinished inner stream.
                    yield from parts  # Preserve Streamlit's graph event format.
        finally:  # Run on success, error, interrupt, or generator close.
            reset_budget_account(scope)  # Clear the summary-account scope.

    def with_config(self, config: RunnableConfig | None = None, **kwargs: Any) -> "BudgetedGraph":  # Keep bound graph settings behind the same run guard.
        return BudgetedGraph(self._graph.with_config(config, **kwargs), self._budget)  # Never return an unguarded graph binding.

    def __getattr__(self, name: str) -> Any:  # Preserve state inspection and other graph methods.
        if name in {"ainvoke", "astream", "batch", "abatch", "transform", "atransform", "astream_events", "astream_log", "stream_events"}:  # Block unguarded execution methods.
            raise AttributeError(f"{name} is not available on a budgeted graph; use invoke or stream.")  # Fail closed instead of bypassing limits.
        return getattr(self._graph, name)  # Delegate get_state and normal compiled-graph attributes.

from agent._internal.schema.trusted_context import trusted_context  # Resolve authenticated server context or trusted local context.
"""Apply an account-scoped five-minute token allowance to secure graph model calls."""  # Keep quota logic beside its middleware.

import atexit  # Close the feature-owned connection pool on shutdown.
import asyncio  # Keep accounting transactions outside the event loop.
from collections.abc import Awaitable  # Type asynchronous model continuations.
from agent._internal.async_utils import finish_blocking  # Settle reservations before leaving cancelled calls.
import os  # Read backend database settings when the budget is first used.
from contextvars import ContextVar, Token  # Pass the trusted account into summarization calls.
from dataclasses import dataclass  # Keep a reservation's window identity together.
from datetime import datetime, timedelta  # Type reset timestamps and fixed windows.
from threading import Lock  # Open the pool once per process.
from typing import Any, Callable  # Type LangChain model responses and handlers.

from langchain.agents.middleware import AgentMiddleware  # Join the agent's flat middleware list.
from langchain.agents.middleware.types import ModelRequest, ModelResponse  # Inspect model requests and results.
from langchain.agents.middleware.summarization import DEFAULT_SUMMARY_PROMPT  # Preserve the built-in summary instructions.
from langchain_core.messages import AIMessage, BaseMessage  # Count and read model messages.
from langchain_core.messages import get_buffer_string  # Serialize the conversation for the summary prompt.
from langchain_core.messages.utils import count_tokens_approximately  # Reserve an approximate input allowance.
from langchain_core.runnables import RunnableLambda  # Meter the summarizer's separate model call.
from psycopg.conninfo import make_conninfo  # Quote PostgreSQL settings safely.
from psycopg_pool import ConnectionPool  # Share connections without sharing quota state in Python.

from agent._internal.schema.context import MyAgentContext  # Read the trusted account identity.

TOKEN_LIMIT: int = 100_000  # Give each account a demonstrable five-minute allowance.
WINDOW_SECONDS: int = 300  # Reset a window five minutes after its first charged call.
EXPECTED_OUTPUT_TOKENS: int = 1_024  # Reserve room for a normal response before its usage is known.
_active_budget: ContextVar[tuple[int, bool] | None] = ContextVar("active_budget", default=None)  # Scope summary accounting to the active graph invocation.
_pool: ConnectionPool | None = None  # Open this feature's database pool lazily.
_pool_lock: Lock = Lock()  # Prevent two first requests from opening separate pools.


class TokenBudgetExceeded(RuntimeError):  # Carry only safe quota details to Agent Chat.
    budget_error_code: str = "tokens"  # Let the page recognize this error without importing graph internals.

    def __init__(self, reset_at: datetime) -> None:  # Report the next allowance window.
        self.reset_at: datetime = reset_at  # Keep the database's timezone-aware timestamp.
        super().__init__("The five-minute token allowance is used. Try again after it resets.")  # Avoid exposing account or SQL data.


@dataclass(frozen=True)  # Keep reservation accounting stable across a model call.
class TokenReservation:  # Identify one account window and the amount held for the call.
    account_id: int  # Match the trusted caller.
    window_started_at: datetime  # Avoid debiting a later window after a reset.
    estimated_tokens: int  # Release the unused part after provider usage arrives.


def _get_pool() -> ConnectionPool:  # Use a separate backend pool for token accounting.
    global _pool  # Reuse the pool after lazy initialization.
    with _pool_lock:  # Serialize first-use setup.
        if _pool is None or _pool.closed:  # Open a new pool after process start or shutdown.
            conninfo: str = make_conninfo(  # Build a credential-safe connection string.
                host=os.environ["POSTGRES_HOST"],  # Select the configured PostgreSQL server.
                port=os.environ["POSTGRES_PORT"],  # Select its configured port.
                dbname=os.environ["POSTGRES_DB"],  # Keep counters in the persistent application database.
                user=os.environ["POSTGRES_USER"],  # Use only the trusted backend login.
                password=os.environ["POSTGRES_PASSWORD"],  # Do not put credentials in errors or traces.
                sslmode=os.environ.get("PGSSLMODE", "prefer"),  # Preserve the deployment's transport setting.
            )  # Finish connection settings.
            _pool = ConnectionPool(conninfo=conninfo, min_size=1, max_size=10, timeout=10, open=True)  # Bound database connections.
        return _pool  # Return the open pool.


@atexit.register  # Release this middleware's database resources at shutdown.
def close_token_budget_pool() -> None:  # Close a pool opened by token accounting.
    global _pool  # Clear the cached resource.
    with _pool_lock:  # Avoid a concurrent first-use race.
        if _pool is not None and not _pool.closed:  # Close only an active pool.
            _pool.close()  # Release its database sessions.
        _pool = None  # Permit later use in a fresh test process.


def bind_budget_account(account_id: int, enabled: bool) -> Token[tuple[int, bool] | None]:  # Supply the account and trusted budget mode to summaries.
    return _active_budget.set((account_id, enabled))  # Keep the value local to this thread or async task.


def reset_budget_account(token: Token[tuple[int, bool] | None]) -> None:  # End the account scope after graph execution.
    _active_budget.reset(token)  # Prevent a later request from inheriting the account.


def _reserve_tokens(account_id: int, estimate: int, limit: int, window_seconds: int) -> TokenReservation:  # Atomically hold capacity before a model call.
    with _get_pool().connection() as connection:  # Return the session after its transaction.
        with connection.cursor() as cursor:  # Lock only this account's window.
            cursor.execute(  # Create a window on first use without racing another worker.
                "INSERT INTO agent_data.agent_token_windows (account_id, window_started_at, window_ends_at) "
                "VALUES (%s, clock_timestamp(), clock_timestamp() + (%s * interval '1 second')) "
                "ON CONFLICT (account_id) DO NOTHING",  # Let another process win first creation.
                (account_id, window_seconds),  # Use the trusted account and configured interval.
            )  # Finish first-use insertion.
            cursor.execute(  # Lock the row before checking or changing its counters.
                "SELECT window_started_at, window_ends_at, used_tokens, reserved_tokens, clock_timestamp() "
                "FROM agent_data.agent_token_windows WHERE account_id = %s FOR UPDATE",  # Serialize concurrent reservations.
                (account_id,),  # Select this account only.
            )  # Finish the locked read.
            started_at, ends_at, used, reserved, now = cursor.fetchone()  # Read the current database-clock window.
            if now >= ends_at:  # Start a fresh fixed window after five minutes.
                started_at = now  # Anchor the next window at this request.
                ends_at = now + timedelta(seconds=window_seconds)  # Compute its reset time.
                used = 0  # Forget usage from the expired window.
                reserved = 0  # Forget reservations owned by the expired window.
                cursor.execute(  # Replace the expired row while it remains locked.
                    "UPDATE agent_data.agent_token_windows SET window_started_at = %s, window_ends_at = %s, "
                    "used_tokens = 0, reserved_tokens = 0 WHERE account_id = %s",  # Keep one row per account.
                    (started_at, ends_at, account_id),  # Write the new fixed window.
                )  # Finish the reset.
            if used + reserved + estimate > limit:  # Refuse a call that cannot fit its reservation.
                raise TokenBudgetExceeded(ends_at)  # Report a safe reset time.
            cursor.execute(  # Hold tokens against concurrent model calls.
                "UPDATE agent_data.agent_token_windows SET reserved_tokens = reserved_tokens + %s WHERE account_id = %s",  # Change one account row.
                (estimate, account_id),  # Reserve the estimated call size.
            )  # Finish reservation.
    return TokenReservation(account_id=account_id, window_started_at=started_at, estimated_tokens=estimate)  # Reconcile after the model returns.


def _settle_tokens(reservation: TokenReservation, actual_tokens: int | None) -> None:  # Charge provider usage or retain the estimate.
    charged: int = actual_tokens if actual_tokens is not None else reservation.estimated_tokens  # Keep full reservation if metadata is missing.
    with _get_pool().connection() as connection:  # Commit the final account counter.
        with connection.cursor() as cursor:  # Update only the window that issued the reservation.
            cursor.execute(  # Ignore a response that completes after its window has been replaced.
                "UPDATE agent_data.agent_token_windows SET reserved_tokens = reserved_tokens - %s, "
                "used_tokens = used_tokens + %s WHERE account_id = %s AND window_started_at = %s "
                "AND reserved_tokens >= %s",  # Never underflow a reservation counter.
                (reservation.estimated_tokens, charged, reservation.account_id, reservation.window_started_at, reservation.estimated_tokens),  # Reconcile the held amount.
            )  # Finish settlement.


def _usage_tokens(message: BaseMessage) -> int | None:  # Prefer provider-reported input plus output usage.
    if not isinstance(message, AIMessage):  # Ignore non-model messages.
        return None  # Keep the reservation if no model response is available.
    usage: dict[str, Any] | None = message.usage_metadata  # Read normalized LangChain usage metadata.
    if not usage:  # Treat absent metadata as unknown usage.
        return None  # Retain the conservative estimate.
    total: Any = usage.get("total_tokens")  # Include both prompt and generated tokens.
    return total if isinstance(total, int) and not isinstance(total, bool) and total >= 0 else None  # Reject malformed provider counts.


class TokenBudgetMiddleware(AgentMiddleware):  # Meter answering model calls and provide a metered summarizer.
    def __init__(self, limit: int = TOKEN_LIMIT, window_seconds: int = WINDOW_SECONDS) -> None:  # Configure this graph's quota.
        self.limit: int = limit  # Share one amount across an account's calls.
        self.window_seconds: int = window_seconds  # Use fixed windows from first charged use.

    def wrap_model_call(self, request: ModelRequest[MyAgentContext], handler: Callable[[ModelRequest[MyAgentContext]], ModelResponse[Any]]) -> ModelResponse[Any]:  # Meter one answering model request.
        context: MyAgentContext = trusted_context(request.runtime.context)  # Read the trusted invocation context.
        account_id: int = context["user_id"]  # Keep model arguments out of account selection.
        messages: list[BaseMessage] = [*request.messages]  # Count the visible model input.
        if request.system_message is not None:  # Include temporary system context.
            messages.insert(0, request.system_message)  # Charge its estimated tokens too.
        estimate: int = max(1, count_tokens_approximately(messages, tools=request.tools) + EXPECTED_OUTPUT_TOKENS)  # Reserve input and normal output.
        reservation: TokenReservation = _reserve_tokens(account_id, estimate, self.limit, self.window_seconds)  # Check quota before calling the provider.
        actual: int | None = None  # Keep the estimate until a complete response arrives.
        succeeded: bool = False  # Distinguish unknown usage from a failed call.
        try:  # Release or settle the reservation even if the provider fails.
            response: ModelResponse[Any] = handler(request)  # Continue the normal model call.
            actual = sum(value for message in response.result if (value := _usage_tokens(message)) is not None) or None  # Read all reported model messages.
            succeeded = True  # Keep the estimate if the provider omitted usage.
            return response  # Leave the response unchanged.
        finally:  # Prevent a failed call from reserving tokens for the full window.
            _settle_tokens(reservation, actual if succeeded else 0)  # Charge actual or estimated usage; release failed calls.

    def create_summarizer(self, model: Any) -> RunnableLambda:  # Meter LangChain's separate summary model call.
        def summarize(messages: list[BaseMessage]) -> str:  # Return the summary text expected by SummarizationMiddleware.
            scope: tuple[int, bool] | None = _active_budget.get()  # Read the graph wrapper's trusted account and budget mode.
            if scope is None:  # Refuse an unscoped summary in the secure graph.
                raise RuntimeError("The summary has no active budget account.")  # Avoid an uncharged provider call.
            formatted_messages: str = get_buffer_string(messages, format="xml")  # Match the built-in summary serializer.
            prompt: str = DEFAULT_SUMMARY_PROMPT.format(messages=formatted_messages).rstrip()  # Preserve the normal summary task.
            account_id, enabled = scope  # Keep this summary in the invocation's account and budget mode.
            if not enabled:  # Experiment disables summary token accounting too.
                return model.invoke(prompt).text  # Preserve normal summarization without database counters.
            estimate: int = max(1, count_tokens_approximately(prompt) + EXPECTED_OUTPUT_TOKENS)  # Reserve summary input and output.
            reservation: TokenReservation = _reserve_tokens(account_id, estimate, self.limit, self.window_seconds)  # Check the same account window.
            response: AIMessage | None = None  # Track whether the provider returned usage.
            succeeded: bool = False  # Distinguish missing usage from an exception.
            try:  # Keep a failed model call from holding capacity.
                response = model.invoke(prompt)  # Generate a summary from the normal instructions.
                from agent._internal.observability import record_usage  # Preserve a sanitized summary diagnostic.
                record_usage(response, "summarization")  # Keep summaries separate from answering-model call limits.
                succeeded = True  # Treat a returned summary as billable even without metadata.
                return response.text  # Give LangChain plain summary text.
            finally:  # Reconcile the summary's token use.
                _settle_tokens(reservation, _usage_tokens(response) if succeeded and response is not None else (None if succeeded else 0))  # Charge actual, estimate, or zero.
        async def asummarize(messages: list[BaseMessage]) -> str:  # Meter the summarizer's asynchronous model path.
            scope: tuple[int, bool] | None = _active_budget.get()  # Use the factory's authenticated account scope.
            if scope is None:  # Fail closed on an unguarded secure summary.
                raise RuntimeError("The summary has no active budget account.")  # Avoid uncharged model calls.
            prompt: str = DEFAULT_SUMMARY_PROMPT.format(messages=get_buffer_string(messages, format="xml")).rstrip()  # Preserve synchronous prompt formatting.
            account_id, enabled = scope  # Read the graph-bound budget mode.
            if not enabled:  # Retain trusted local experiment behavior.
                return (await model.ainvoke(prompt)).text  # Await the provider directly.
            estimate: int = max(1, count_tokens_approximately(prompt) + EXPECTED_OUTPUT_TOKENS)  # Reserve the same summary allowance.
            response: Any = await self._meter_async(account_id, estimate, lambda: model.ainvoke(prompt), _usage_tokens)  # Share cancellation-safe accounting.
            from agent._internal.observability import record_usage  # Observe the completed metered summary.
            record_usage(response, "summarization")  # Preserve actual provider usage in the saved diagnostics.
            return response.text  # Return the plain summary text.
        return RunnableLambda(summarize, afunc=asummarize)  # Support both local and server summarization.

    async def _meter_async(self, account_id: int, estimate: int, handler: Callable[[], Awaitable[Any]], usage: Callable[[Any], int | None]) -> Any:  # Reconcile one complete asynchronous model call.
        pending: asyncio.Task[TokenReservation] = asyncio.create_task(asyncio.to_thread(_reserve_tokens, account_id, estimate, self.limit, self.window_seconds))  # Reserve without blocking other requests.
        try:  # Retain a committed reservation if cancellation arrives during admission.
            reservation: TokenReservation = await asyncio.shield(pending)  # Wait for the transaction to finish.
        except asyncio.CancelledError:  # Return unused capacity from a late reservation.
            reservation = await pending  # Recover the committed reservation.
            await finish_blocking(_settle_tokens, reservation, 0)  # Release unused capacity.
            raise  # Preserve cancellation.
        actual: int | None = None  # Keep the estimate when usage is unavailable.
        succeeded: bool = False  # Distinguish a completed response from a failed call.
        try:  # Always settle or release the reservation.
            response: Any = await handler()  # Await the normal provider path.
            actual = usage(response)  # Read only provider-reported usage.
            succeeded = True  # Treat missing usage as the conservative estimate.
            return response  # Preserve the complete response object.
        finally:  # Reconcile successful, failed, and cancelled calls.
            await finish_blocking(_settle_tokens, reservation, actual if succeeded else 0)  # Finish accounting before returning.

    async def awrap_model_call(self, request: ModelRequest[MyAgentContext], handler: Callable[[ModelRequest[MyAgentContext]], Awaitable[ModelResponse[Any]]]) -> ModelResponse[Any]:  # Preserve secure accounting in Agent Server.
        context: MyAgentContext = trusted_context(request.runtime.context)  # Read server-authenticated identity.
        messages: list[BaseMessage] = list(request.messages)  # Count the answering model's visible input.
        if request.system_message is not None:  # Include temporary system instructions.
            messages.insert(0, request.system_message)  # Match synchronous accounting.
        estimate: int = max(1, count_tokens_approximately(messages, tools=request.tools) + EXPECTED_OUTPUT_TOKENS)  # Reserve the same allowance.
        def usage(response: ModelResponse[Any]) -> int | None:  # Read the same usage metadata as the synchronous wrapper.
            return sum(value for message in response.result if (value := _usage_tokens(message)) is not None) or None  # Preserve unknown usage as unknown.
        return await self._meter_async(context["user_id"], estimate, lambda: handler(request), usage)  # Meter the complete model call.

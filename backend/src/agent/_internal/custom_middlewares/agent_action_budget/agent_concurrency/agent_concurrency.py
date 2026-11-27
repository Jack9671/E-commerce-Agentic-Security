from agent._internal.schema.trusted_context import trusted_context  # Resolve authenticated server context or trusted local context.
"""Limit simultaneous secure graph invocations across application processes."""  # Keep run leases with their middleware.

import atexit  # Close this feature's database pool at process exit.
import asyncio  # Admit and release asynchronous runs without blocking the event loop.
import logging  # Report heartbeat failures without disclosing credentials.
import os  # Read backend PostgreSQL settings.
from contextlib import contextmanager  # Hold a lease for one complete graph invocation.
from contextlib import asynccontextmanager  # Hold an async lease around server execution.
from collections.abc import AsyncIterator  # Type the server execution lifetime.
from agent._internal.async_utils import finish_blocking  # Finish release transactions on cancellation.
from contextvars import ContextVar, Token  # Verify a graph hook belongs to its wrapper.
from threading import Event, Lock, Thread  # Refresh leases and guard lazy pool setup.
from typing import Any, Iterator  # Type the lease lifetime.
from uuid import UUID, uuid4  # Give each invocation a distinct lease.

from langchain.agents.middleware import AgentMiddleware  # Join the secure graph's middleware list.
from langgraph.runtime import Runtime  # Read trusted account context in the graph hook.
from psycopg.conninfo import make_conninfo  # Quote connection settings safely.
from psycopg_pool import ConnectionPool  # Use backend sessions for atomic admission.

from agent._internal.schema.context import MyAgentContext  # Type the authenticated caller.

PER_ACCOUNT_LIMIT: int = 2  # Allow two complete runs for one account.
GLOBAL_LIMIT: int = 10  # Allow ten complete runs across all accounts.
LEASE_SECONDS: int = 120  # Recover abandoned slots after a server failure.
HEARTBEAT_SECONDS: int = 30  # Keep a live run's lease from expiring.
ADMISSION_LOCK_ID: int = 428110005  # Serialize global and account admission in PostgreSQL.
_active_lease: ContextVar[tuple[int, UUID] | None] = ContextVar("agent_run_lease", default=None)  # Scope a lease to one invocation.
_pool: ConnectionPool | None = None  # Open a pool only when a secure run starts.
_pool_lock: Lock = Lock()  # Protect first-use setup.
_logger: logging.Logger = logging.getLogger(__name__)  # Keep errors out of user-facing text.


class AgentConcurrencyLimitExceeded(RuntimeError):  # Carry a safe refusal to Agent Chat.
    budget_error_code: str = "concurrency"  # Identify this budget error across the graph boundary.

    def __init__(self) -> None:  # Explain that no slot is currently available.
        super().__init__("Too many agent requests are running. Try again shortly.")  # Avoid exposing account or database details.


def _get_pool() -> ConnectionPool:  # Open a backend pool owned by this feature.
    global _pool  # Reuse its connections across graph invocations.
    with _pool_lock:  # Avoid duplicate pools on concurrent first requests.
        if _pool is None or _pool.closed:  # Reopen after a test or process shutdown.
            conninfo: str = make_conninfo(  # Build the PostgreSQL connection safely.
                host=os.environ["POSTGRES_HOST"],  # Select the configured database server.
                port=os.environ["POSTGRES_PORT"],  # Select its configured port.
                dbname=os.environ["POSTGRES_DB"],  # Share run slots in the persistent application database.
                user=os.environ["POSTGRES_USER"],  # Use the trusted backend login.
                password=os.environ["POSTGRES_PASSWORD"],  # Keep the secret out of output.
                sslmode=os.environ.get("PGSSLMODE", "prefer"),  # Respect the deployment transport setting.
            )  # Finish connection settings.
            _pool = ConnectionPool(conninfo=conninfo, min_size=1, max_size=12, timeout=10, open=True)  # Permit heartbeat and admission traffic.
        return _pool  # Return the open pool.


@atexit.register  # Close this middleware's sessions when the process exits.
def close_agent_concurrency_pool() -> None:  # Drop the lazy pool.
    global _pool  # Clear the cached resource.
    with _pool_lock:  # Avoid racing first-use setup.
        if _pool is not None and not _pool.closed:  # Close only an active pool.
            _pool.close()  # Release its database connections.
        _pool = None  # Permit a later test to open a fresh pool.


def _acquire_lease(account_id: int, thread_id: str | None, per_account_limit: int, global_limit: int) -> UUID:  # Admit one whole graph run atomically.
    run_id: UUID = uuid4()  # Give this invocation a unique identity.
    with _get_pool().connection() as connection:  # Commit admission as one transaction.
        with connection.cursor() as cursor:  # Lock the shared count before checking it.
            cursor.execute("SELECT pg_advisory_xact_lock(%s)", (ADMISSION_LOCK_ID,))  # Serialize admissions across app processes.
            cursor.execute("DELETE FROM agent_data.agent_run_leases WHERE expires_at <= clock_timestamp()")  # Recover expired crash leases.
            cursor.execute(  # Count all live runs and those owned by this account.
                "SELECT COUNT(*), COUNT(*) FILTER (WHERE account_id = %s) FROM agent_data.agent_run_leases",  # Read both limits together.
                (account_id,),  # Count the authenticated account.
            )  # Finish the count query.
            global_count, account_count = cursor.fetchone()  # Read counts under the admission lock.
            if global_count >= global_limit or account_count >= per_account_limit:  # Refuse either exceeded limit.
                raise AgentConcurrencyLimitExceeded()  # Leave other leases untouched.
            if thread_id is not None:  # Protect one checkpoint thread from concurrent resumes.
                cursor.execute(  # Check the exact trusted conversation key.
                    "SELECT EXISTS (SELECT 1 FROM agent_data.agent_run_leases WHERE thread_id = %s)",  # Inspect active leases only.
                    (thread_id,),  # Bind the thread identifier.
                )  # Finish the thread check.
                if cursor.fetchone()[0]:  # Do not run one conversation twice at once.
                    raise AgentConcurrencyLimitExceeded()  # Use the same safe retry response.
            cursor.execute(  # Allocate one global and one account slot.
                "INSERT INTO agent_data.agent_run_leases (run_id, account_id, thread_id, expires_at) "
                "VALUES (%s, %s, %s, clock_timestamp() + (%s * interval '1 second'))",  # Give crashes a bounded recovery time.
                (run_id, account_id, thread_id, LEASE_SECONDS),  # Persist only identifiers and expiry.
            )  # Finish admission.
    return run_id  # Keep the lease ID for heartbeat and release.


def _refresh_lease(run_id: UUID) -> None:  # Extend one still-active run.
    with _get_pool().connection() as connection:  # Commit one heartbeat update.
        connection.execute(  # Extend only this run's lease.
            "UPDATE agent_data.agent_run_leases SET expires_at = clock_timestamp() + (%s * interval '1 second') WHERE run_id = %s",  # Avoid recreating released leases.
            (LEASE_SECONDS, run_id),  # Bind the configured lifetime and run ID.
        )  # Finish the heartbeat.


def _release_lease(run_id: UUID) -> None:  # Free a run slot after success, failure, or pause.
    with _get_pool().connection() as connection:  # Commit the release.
        connection.execute("DELETE FROM agent_data.agent_run_leases WHERE run_id = %s", (run_id,))  # Delete exactly one lease.


def _heartbeat(run_id: UUID, stopped: Event) -> None:  # Keep a long-running graph counted.
    while not stopped.wait(HEARTBEAT_SECONDS):  # Stop promptly when the invocation ends.
        try:  # Retry on the next interval after a transient connection failure.
            _refresh_lease(run_id)  # Push the lease expiry forward.
        except Exception:  # Avoid logging connection details or credentials.
            _logger.warning("Agent action budget lease heartbeat failed")  # Keep a safe operational trace.


class AgentConcurrencyLimitMiddleware(AgentMiddleware):  # Verify and manage complete-run leases.
    def __init__(self, per_account_limit: int = PER_ACCOUNT_LIMIT, global_limit: int = GLOBAL_LIMIT) -> None:  # Bind configured counts.
        self.per_account_limit: int = per_account_limit  # Limit one account across chat threads.
        self.global_limit: int = global_limit  # Limit all accounts across processes.

    @contextmanager  # Bind the lease through the graph wrapper's entire call.
    def run(self, account_id: int, thread_id: str | None = None) -> Iterator[None]:  # Admit and release one invocation.
        run_id: UUID = _acquire_lease(account_id, thread_id, self.per_account_limit, self.global_limit)  # Refuse before graph work starts.
        scope: Token[tuple[int, UUID] | None] = _active_lease.set((account_id, run_id))  # Make the lease visible to the graph hook.
        stopped: Event = Event()  # Signal the heartbeat to stop on any exit.
        worker: Thread = Thread(target=_heartbeat, args=(run_id, stopped), daemon=True)  # Keep a long run's slot alive.
        started: bool = False  # Release the database lease even if thread startup fails.
        try:  # Hold the slot through model and tool work.
            worker.start()  # Begin refreshing without blocking the graph.
            started = True  # Join only a started heartbeat worker.
            yield  # Execute the graph once.
        finally:  # Release on completion, error, cancellation, or interrupt.
            stopped.set()  # Stop future heartbeats.
            if started:  # A thread that never started cannot be joined.
                worker.join(timeout=1)  # Avoid blocking the caller on a slow database heartbeat.
            _active_lease.reset(scope)  # Keep another request from inheriting this lease.
            _release_lease(run_id)  # Free both the account and global capacity.

    def before_agent(self, state: Any, runtime: Runtime[MyAgentContext]) -> None:  # Reject an unwrapped secure graph invocation.
        if trusted_context(runtime.context)["agent_action_budget_middleware_enabled"] is False:  # Experiment does not acquire run slots.
            return  # Permit the trusted unbudgeted invocation.
        account_id: int = trusted_context(runtime.context)["user_id"]  # Read the trusted account supplied to the graph.
        active: tuple[int, UUID] | None = _active_lease.get()  # Read the wrapper's current lease.
        if active is None or active[0] != account_id:  # Require an admitted invocation for this account.
            raise RuntimeError("Secure graph invocation is missing its action-budget lease.")  # Fail before model or tools run.

    @asynccontextmanager  # Let the Agent Server factory own one complete run lease.
    async def arun(self, account_id: int, thread_id: str | None = None) -> AsyncIterator[None]:  # Preserve limits across asynchronous model and tool calls.
        admission: asyncio.Task[UUID] = asyncio.create_task(asyncio.to_thread(_acquire_lease, account_id, thread_id, self.per_account_limit, self.global_limit))  # Acquire atomically in a worker thread.
        try:  # Do not abandon a lease acquired during cancellation.
            run_id: UUID = await asyncio.shield(admission)  # Wait for the admission transaction to finish.
        except asyncio.CancelledError:  # Compensate for a late admission before propagating cancellation.
            run_id = await admission  # Recover the committed lease identifier.
            await finish_blocking(_release_lease, run_id)  # Release the slot that no run will use.
            raise  # Preserve cancellation.
        scope: Token[tuple[int, UUID] | None] = _active_lease.set((account_id, run_id))  # Bind the lease in the executing task.
        stopped: Event = Event()  # Stop the existing heartbeat on every exit.
        worker: Thread = Thread(target=_heartbeat, args=(run_id, stopped), daemon=True)  # Reuse the proven database heartbeat.
        started: bool = False  # Handle a heartbeat startup failure safely.
        try:  # Hold the lease through the complete graph execution.
            worker.start()  # Refresh the lease independently of event-loop work.
            started = True  # Join only a started thread.
            yield  # Execute, stream, interrupt, or resume the compiled graph.
        finally:  # Release on success, error, cancellation, or human-review interruption.
            stopped.set()  # Prevent future heartbeat writes.
            _active_lease.reset(scope)  # Clear task-local ownership before cleanup.
            try:  # Finish heartbeat shutdown outside the event loop.
                if started:  # A thread must have started before it can be joined.
                    await finish_blocking(worker.join, 1)  # Preserve the existing bounded join.
            finally:  # Always release even if heartbeat joining is interrupted.
                await finish_blocking(_release_lease, run_id)  # Commit the lease release before returning.

"""Verify real budget transactions and native asynchronous agent behavior."""  # Use only a disposable database and deterministic model.

import asyncio  # Exercise cancellation and asynchronous execution.
from importlib import import_module  # Load the actual hyphenated skill tool.
from pathlib import Path  # Add workspace-owned test helpers to the import path.
import sys  # Import the deterministic test model without production hooks.
from types import SimpleNamespace  # Supply minimal trusted local runtime objects.
from typing import Any  # Type native graph and synthetic account fixtures.
import pytest  # Parametrize whole-run and review scenarios.
from langchain_core.messages import HumanMessage  # Exercise summarization with native messages.
from langgraph.checkpoint.memory import InMemorySaver  # Resume real review interrupts without an external checkpoint database.
from langgraph.types import Command  # Supply review decisions through the native graph protocol.
from traditional_database.connection import connect_database  # Inspect actual budget and lease rows.
from agent._internal.custom_middlewares.agent_action_budget.agent_concurrency.agent_concurrency import AgentConcurrencyLimitMiddleware  # Exercise whole-run admission and release.
from agent._internal.custom_middlewares.agent_action_budget.token_budget.token_budget import TokenBudgetMiddleware, bind_budget_account, reset_budget_account  # Exercise real quota settlement.

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "helpers"))  # Keep the fake model under the required workspace.
from fake_model import FakeModel  # Substitute only model provider calls.

pytestmark = pytest.mark.integration  # Require the isolated loopback database.



@pytest.fixture(autouse=True)  # Keep mandatory memory enabled while substituting external providers.
def isolated_memory(monkeypatch: Any) -> Any:  # Exercise the actual scheduler with a local store.
    from functools import lru_cache  # Preserve the production cleanup interface.
    from langgraph.store.memory import InMemoryStore  # Avoid embedding calls in budget and review tests.
    from agent._internal.custom_middlewares.long_term_memory import long_term_memory as memory  # Patch dependencies rather than public runtime flags.
    @lru_cache(maxsize=1)  # Match the real lazy store contract.
    def store() -> InMemoryStore:  # Return the fixture-owned memory store.
        return InMemoryStore()  # Keep synthetic reflection state local.
    memory.close_long_term_memory_executor()  # End earlier jobs before replacing dependencies.
    monkeypatch.setattr(memory, "get_long_term_memory_store", store)  # Preserve mandatory memory hooks.
    monkeypatch.setattr(memory, "_reflect_long_term_memory", lambda payload: None)  # Replace only provider-dependent extraction.
    monkeypatch.setattr(memory, "REFLECTION_DELAY_SECONDS", 0.01)  # Keep graceful-drain checks fast.
    yield  # Execute the production graph behavior.
    memory.close_long_term_memory_executor()  # Drain while the fixture's store is still installed.


def local_context(account: Any) -> dict[str, Any]:  # Build explicit trusted local invocation context.
    return {"user_id": account.account_id, "role": account.role, "user_timezone": "UTC", "current_location_address": None}  # Keep every existing local context field explicit.


def lease_count() -> int:  # Inspect committed admission state.
    with connect_database() as connection:  # Borrow an independent observer connection.
        return connection.execute("SELECT COUNT(*) AS total FROM agent_data.agent_run_leases").fetchone()["total"]  # Count all active test leases.


@pytest.mark.parametrize("outcome", ["success", "error", "cancel"])  # Check all async whole-run exits.
async def test_async_lease_cleanup(database: None, outcome: str) -> None:  # Prove that abandoned runs release capacity.
    concurrency: AgentConcurrencyLimitMiddleware = AgentConcurrencyLimitMiddleware()  # Use real PostgreSQL admission logic.
    entered: asyncio.Event = asyncio.Event()  # Cancel only after the lease has been acquired.
    async def run() -> None:  # Hold one real lease across asynchronous work.
        async with concurrency.arun(101, "test-thread"):  # Acquire the database-backed run slot.
            assert lease_count() == 1  # Verify the slot is visible to another session.
            entered.set()  # Signal that admission completed.
            if outcome == "error":  # Exercise exceptional graph completion.
                raise ValueError("synthetic failure")  # Trigger context-manager cleanup.
            if outcome == "cancel":  # Remain active until the caller cancels.
                await asyncio.Event().wait()  # Keep the lease alive across the wait.
    task: asyncio.Task[None] = asyncio.create_task(run())  # Start a simulated asynchronous graph execution.
    if outcome == "cancel":  # Cancel an admitted execution.
        await entered.wait()  # Avoid cancelling before admission.
        task.cancel()  # Simulate server-side cancellation.
    if outcome == "success":  # Expect ordinary completion.
        await task  # Wait for release.
    else:  # Preserve the original cancellation or execution error.
        with pytest.raises(asyncio.CancelledError if outcome == "cancel" else ValueError):  # Require propagation after cleanup.
            await task  # Wait for the finally block to finish.
    assert lease_count() == 0  # Release all whole-run capacity on every exit.


async def test_summary_accounting_sync_and_async(database: None) -> None:  # Charge summaries to the same account window.
    budget: TokenBudgetMiddleware = TokenBudgetMiddleware()  # Use production reservation and settlement logic.
    scope: Any = bind_budget_account(101, True)  # Bind trusted summary accounting.
    try:  # Always restore the task-local account scope.
        summarizer: Any = budget.create_summarizer(FakeModel())  # Use known provider usage of two tokens per response.
        assert summarizer.invoke([HumanMessage(content="Hello")])  # Exercise synchronous summary accounting.
        assert await summarizer.ainvoke([HumanMessage(content="Hello")])  # Exercise asynchronous summary accounting.
    finally:  # Prevent account state from leaking between tests.
        reset_budget_account(scope)  # Restore the prior summary scope.
    with connect_database() as connection:  # Read committed quota state.
        row: Any = connection.execute("SELECT used_tokens, reserved_tokens FROM agent_data.agent_token_windows WHERE account_id = 101").fetchone()  # Inspect the same account window.
    assert row == {"used_tokens": 4, "reserved_tokens": 0}  # Charge actual usage and release unused reservations.


async def test_summary_retains_display_history_and_measurements(accounts: dict[str, Any], monkeypatch: Any) -> None:  # Keep model compaction independent of the chat transcript.
    from langchain.agents import create_agent  # Exercise the framework's actual summarization node.
    from agent._internal.observability import ObservabilityMiddleware, ObservedSummarizationMiddleware, comparison_summarizer  # Use the shared instrumentation path.
    from agent._internal.schema.my_agent_state import MyAgentState  # Keep private history and diagnostic reducers enabled.
    from agent._internal.custom_middlewares.user_context_engineer.user_context_engineer import UserContextEngineer  # Prepare the final system context.
    import agent._internal.model as models  # Replace provider selection only.
    fake: FakeModel = FakeModel()  # Supply known usage for the summary and answer.
    monkeypatch.setattr(models, "get_answer_model", lambda mode="off": fake)  # Avoid external providers.
    summarizer: Any = ObservedSummarizationMiddleware(model=fake, trigger=("tokens", 200), keep=("messages", 1), summarizer=comparison_summarizer(fake))  # Trigger compaction with a small synthetic history.
    graph: Any = create_agent(model=fake, state_schema=MyAgentState, middleware=[ObservabilityMiddleware(secure=False), summarizer, UserContextEngineer()], checkpointer=InMemorySaver())  # Keep unrelated tools outside this focused check.
    messages: list[HumanMessage] = [HumanMessage(content=f"Fact {index}: " + "example " * 100, id=f"history-{index}") for index in range(10)]  # Produce enough input for an actual summary.
    configuration: dict[str, Any] = {"configurable": {"thread_id": "summary-history"}}  # Inspect private channels through their checkpoint rather than public graph output.
    result: Any = await graph.ainvoke({"messages": messages}, config=configuration, context=local_context(accounts["customer"]))  # Execute the asynchronous compaction and answer nodes.
    saved: Any = (await graph.aget_state(configuration)).values  # PrivateStateAttr intentionally omits these fields from normal graph output.
    assert len(result["messages"]) < len(messages)  # Compact the model's next input.
    assert all(any(record["content"] == message.content for record in saved["display_history"]) for message in messages)  # Retain every original user message in the interface history.
    assert saved["diagnostics"]["summary_calls"] == saved["diagnostics"]["model_calls"] == 1  # Preserve both measurements across separate graph tasks.
    assert [call["phase"] for call in saved["diagnostics"]["calls"]] == ["summarization", "answer"]  # Keep answering and summary usage distinct.


async def test_cancelled_model_releases_tokens(database: None) -> None:  # Avoid holding unused quota after cancellation.
    budget: TokenBudgetMiddleware = TokenBudgetMiddleware()  # Use the real asynchronous meter.
    entered: asyncio.Event = asyncio.Event()  # Cancel after the reservation commits.
    async def model_call() -> Any:  # Simulate a provider call that has not returned usage.
        entered.set()  # Signal that quota admission finished.
        await asyncio.Event().wait()  # Wait until the caller cancels.
    task: asyncio.Task[Any] = asyncio.create_task(budget._meter_async(101, 100, model_call, lambda result: None))  # Reserve through the production helper.
    await entered.wait()  # Ensure the reservation exists.
    task.cancel()  # Simulate cancellation during provider execution.
    with pytest.raises(asyncio.CancelledError):  # Preserve cancellation after accounting.
        await task  # Wait for settlement.
    with connect_database() as connection:  # Verify committed cleanup.
        row: Any = connection.execute("SELECT used_tokens, reserved_tokens FROM agent_data.agent_token_windows WHERE account_id = 101").fetchone()  # Inspect the reserved allowance.
    assert row == {"used_tokens": 0, "reserved_tokens": 0}  # Return unused capacity.


@pytest.mark.parametrize("decision", ["approve", "edit", "edit_unowned", "reject"])  # Cover review decisions and final policy rechecks.
async def test_native_review_resume(accounts: dict[str, Any], monkeypatch: Any, decision: str) -> None:  # Verify review does not bypass final policy checks.
    import agent._internal.model as model_module  # Replace configured provider selection only.
    from agent import agent_with_security_control as secure_module  # Reuse the actual secure middleware assembly.
    fake: FakeModel = FakeModel()  # Keep every model call deterministic.
    monkeypatch.setattr(model_module, "get_answer_model", lambda mode="off": fake)  # Preserve the user-context model-selection path.
    monkeypatch.setattr(secure_module, "llm", fake)  # Use the same fake for summarization.
    graph: Any = secure_module._build_secure_graph(secure_module._action_budget).builder.compile(checkpointer=InMemorySaver())  # Checkpoint a normal native compiled graph.
    context: dict[str, Any] = local_context(accounts["customer"])  # Opt into human review explicitly.
    configuration: dict[str, Any] = {"configurable": {"thread_id": "review-thread"}}  # Reuse one durable conversation for resume.
    scope: Any = bind_budget_account(accounts["customer"].account_id, True)  # Bind summary accounting around both invocations.
    try:  # Release lease and account scopes even if review validation fails.
        async with secure_module._action_budget.concurrency.arun(accounts["customer"].account_id, "review-thread"):  # Admit the initial run.
            paused: Any = await graph.ainvoke({"messages": [("user", f"refund {accounts['order_id']}")]}, config=configuration, context=context)  # Execute until the refund tool requests review.
        assert paused.get("__interrupt__") and lease_count() == 0  # Pause without holding a concurrency slot.
        answer: dict[str, Any] = {"type": "edit" if decision == "edit_unowned" else decision}  # Use per-call decisions rather than legacy batched decisions.
        if decision in {"edit", "edit_unowned"}:  # Verify edited arguments reach the final policy check.
            target: int = accounts["order_id"]  # Keep valid edits on the owned order.
            if decision == "edit_unowned":  # Try switching the reviewed action to another customer's order.
                with connect_database() as connection:  # Create an unrelated synthetic target.
                    target = connection.execute('INSERT INTO public."order" (customer_id, store_id, receiver_name, receiver_phone, delivery_address, total_amount_vnd) VALUES (%s, %s, \'Other Customer\', \'0901234567\', \'Test delivery address\', 100) RETURNING order_id', (accounts["other"].account_id, accounts["seller"].store_id)).fetchone()["order_id"]  # Use a real unowned order with required receiver fields.
            answer["edited_action"] = {"name": "request_customer_refund", "args": {"order_id": target, "description": "Reviewer edited description"}}  # Keep the action name fixed.
        if decision == "reject":  # Return a reviewer rejection message to the model.
            answer["message"] = "Do not submit this refund."  # Explicitly reject the proposed write.
        async with secure_module._action_budget.concurrency.arun(accounts["customer"].account_id, "review-thread"):  # Acquire a fresh lease for resume.
            completed: Any = await graph.ainvoke(Command(resume=answer), config=configuration, context=context)  # Resume the exact pending tool call.
        assert not completed.get("__interrupt__") and lease_count() == 0  # Complete without leaking a run slot.
        saved: Any = (await graph.aget_state(configuration)).values  # Inspect actual checkpointed presentation after tool execution and review.
        results: list[dict[str, Any]] = [record for record in saved["display_history"] if record["role"] == "tool"]  # Count completion cards separately from assistant requests.
        identifiers: list[str] = [record["tool_call_id"] for record in results]  # Keep real repeated tool calls distinct.
        assert results and len(identifiers) == len(set(identifiers))  # The graph lifecycle must not duplicate a result.
        assert all(record["id"] == f"tool:{record['tool_call_id']}" for record in results)  # Message UUIDs must not change presentation identity.
    finally:  # End the trusted account scope.
        reset_budget_account(scope)  # Restore the previous summary context.
    with connect_database() as connection:  # Inspect actual committed business writes.
        complaints: list[Any] = connection.execute("SELECT description FROM public.complaint").fetchall()  # Count only this test's pending refunds.
    assert len(complaints) == (0 if decision in {"reject", "edit_unowned"} else 1)  # Execute only approved and eligible actions.
    if decision == "edit":  # Confirm the final reviewed arguments were used.
        assert complaints[0]["description"] == "Reviewer edited description"  # Preserve review edits through the shared service.


async def test_tool_adapters_share_policy(accounts: dict[str, Any]) -> None:  # Verify both sync and async tools use the transactional service.
    module: Any = import_module("agent._internal.skills.customer.submit-refund-complaint.tools")  # Load the actual customer skill.
    runtime: Any = SimpleNamespace(context=local_context(accounts["customer"]))  # Supply explicitly trusted local identity.
    result: Any = await module.RequestCustomerRefundTool()._arun(accounts["order_id"], "Damaged", runtime)  # Execute the async adapter.
    assert result["status"] == "delivered_complaint"  # Preserve the legacy tool result shape.
    with pytest.raises(Exception, match="pending or approved"):  # The sync adapter must enforce the same duplicate rule.
        module.RequestCustomerRefundTool()._run(accounts["order_id"], "Duplicate", runtime)  # Try the same action synchronously.


@pytest.mark.parametrize("mode", ["invoke", "stream"])  # Preserve the original trusted synchronous invocation interface.
def test_synchronous_budgeted_graph(accounts: dict[str, Any], monkeypatch: Any, mode: str) -> None:  # Verify the local wrapper still owns complete runs.
    import agent._internal.model as model_module  # Replace only external provider selection.
    from agent import agent_with_security_control as secure_module  # Reuse the real secure assembly and wrapper.
    fake: FakeModel = FakeModel()  # Return a known usage-bearing answer.
    monkeypatch.setattr(model_module, "get_answer_model", lambda selected="off": fake)  # Preserve context-based model selection.
    monkeypatch.setattr(secure_module, "llm", fake)  # Keep the summarizer deterministic.
    wrapped: Any = secure_module.BudgetedGraph(secure_module._build_secure_graph(secure_module._action_budget), secure_module._action_budget)  # Exercise the original whole-run synchronous guard.
    arguments: dict[str, Any] = {"config": {"configurable": {"thread_id": "local-thread"}}, "context": local_context(accounts["customer"])}  # Supply the existing trusted local contract.
    if mode == "invoke":  # Test complete synchronous invocation.
        assert wrapped.invoke({"messages": [("user", "Hello")]}, **arguments)["messages"]  # Return a normal agent response.
    else:  # Test streaming through the same run guard.
        assert list(wrapped.stream({"messages": [("user", "Hello")]}, **arguments))  # Consume the stream to normal completion.
    assert lease_count() == 0  # Release the whole-run lease for both methods.


def test_comparison_tool_keeps_policy_bypass(accounts: dict[str, Any]) -> None:  # Preserve the deliberately nonsecure comparison behavior.
    module: Any = import_module("agent._internal.skills.customer.submit-refund-complaint.tools")  # Load the actual comparison-capable tool class.
    runtime: Any = SimpleNamespace(context=local_context(accounts["other"]))  # Use a real authenticated customer who does not own the order.
    result: Any = module.RequestCustomerRefundTool(enforce_policy=False)._run(accounts["order_id"], "Comparison request", runtime)  # Bind bypass only in trusted construction.
    assert result["complaint_id"] > 0  # Keep the comparison action available for experiments.

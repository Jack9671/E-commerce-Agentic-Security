"""Verify that admission and token rejection happen before protected work."""  # Exercise real shared PostgreSQL limits.

from typing import Any  # Type synthetic model results.
import pytest  # Assert budget-specific failures.
from traditional_database.connection import connect_database  # Observe committed counters.
from agent._internal.custom_middlewares.agent_action_budget.agent_concurrency.agent_concurrency import AgentConcurrencyLimitExceeded, AgentConcurrencyLimitMiddleware  # Exercise real account admission.
from agent._internal.custom_middlewares.agent_action_budget.token_budget.token_budget import TokenBudgetExceeded, TokenBudgetMiddleware  # Exercise real token reservations.

pytestmark = pytest.mark.integration  # Require the isolated loopback database.


async def test_account_concurrency_rejection(database: None) -> None:  # Refuse a second admitted run when the account cap is reached.
    budget: AgentConcurrencyLimitMiddleware = AgentConcurrencyLimitMiddleware(per_account_limit=1)  # Use a small limit for the isolated scenario.
    async with budget.arun(101, "first-thread"):  # Hold one real account slot.
        with pytest.raises(AgentConcurrencyLimitExceeded):  # Reject before entering the protected execution body.
            async with budget.arun(101, "second-thread"):  # Try another conversation for the same account.
                pytest.fail("A rejected run must never execute.")  # Detect admission bypass.
    with connect_database() as connection:  # Verify cleanup after rejection and completion.
        assert connection.execute("SELECT COUNT(*) AS total FROM agent_data.agent_run_leases").fetchone()["total"] == 0  # Release all admitted capacity.


async def test_token_rejection_skips_model(database: None) -> None:  # Refuse a call whose reservation cannot fit.
    budget: TokenBudgetMiddleware = TokenBudgetMiddleware(limit=10)  # Select a small deterministic test allowance.
    async def model_call() -> Any:  # Represent work that must not be started.
        pytest.fail("The model must not be called after token rejection.")  # Detect a quota bypass before any provider work.
    with pytest.raises(TokenBudgetExceeded):  # Reject an oversized reservation atomically.
        await budget._meter_async(101, 11, model_call, lambda response: None)  # Ask for more than the available window.
    with connect_database() as connection:  # Inspect rollback of failed admission.
        row: Any = connection.execute("SELECT used_tokens, reserved_tokens FROM agent_data.agent_token_windows WHERE account_id = 101").fetchone()  # Read any surviving window record.
    assert row is None or row == {"used_tokens": 0, "reserved_tokens": 0}  # Leave no charged or held tokens.

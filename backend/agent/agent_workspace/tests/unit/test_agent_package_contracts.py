"""Agent contracts remain usable without traditional implementation code."""  # Keep native execution preferences narrow.
from agent._internal.schema.trusted_context import AgentRunOptions  # Inspect agent-owned run context.
from agent_api.models import RefundRequest  # Inspect agent-owned review arguments.
from pydantic import ValidationError  # Require strict public input validation.
import pytest  # Check rejected identity and policy overrides.


@pytest.mark.parametrize("extra", [{"user_id": 2}, {"role": "seller"}, {"enforce_policy": False}])  # Authentication owns these values.
def test_run_context_rejects_overrides(extra: dict) -> None:  # Preserve the native agent boundary.
    with pytest.raises(ValidationError):  # Fail before any graph executes.
        AgentRunOptions.model_validate(extra)  # Keep the other team's models unnecessary.


def test_location_and_review_contracts() -> None:  # Preserve both optional location and declared tool arguments.
    assert AgentRunOptions(current_location_address="User-entered current place: Hanoi").current_location_address  # Use the existing nullable location field.
    assert RefundRequest(order_id=25, description="Damaged").order_id == 25  # Keep review payloads compatible with persisted conversations.

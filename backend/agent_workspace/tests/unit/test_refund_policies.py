"""Check readable agent policy denials without database or provider requests."""  # Keep regression tests in the agent workspace.

from types import SimpleNamespace  # Supply only the tool-call fields used by the adapter.
from typing import Any  # Type framework request substitutes.
import pytest  # Cover both middleware execution paths.
from psycopg import OperationalError  # Simulate sanitized database failure.
from langchain_core.messages import ToolMessage  # Verify the actual model-visible result.
from agent_services.errors import ServiceError  # Attribute only authoritative policy failures.
from agent._internal.custom_middlewares.business_policy_enforcement.business_policy_enforcement import BusinessPolicyEnforcement  # Exercise production formatting.

POLICIES: list[tuple[str, str, str]] = [  # Lock the user-requested text independently of implementation constants.
    ("request_customer_refund", "POL-RF-001", "Violating POL-RF-001: The following business action tool request_customer_refund() is only executed if 1) the order belongs to the customer and 2) has 0 pending or approved refund complaint and 3) has delivered or delivered_complaint status."),  # Include all three conditions.
    ("approve_customer_refund_complaint", "POL-RF-002", "Violating POL-RF-002: The following business action tool approve_customer_refund_complaint() is only executed if the complaint belongs to the seller and has pending status."),  # Keep approval readable.
]  # End expected descriptions.


@pytest.mark.parametrize("name,policy_id,expected", POLICIES)  # Check each deterministic action.
async def test_policy_messages_sync_and_async(name: str, policy_id: str, expected: str) -> None:  # Preserve tool identity and denial metadata.
    request: Any = SimpleNamespace(tool_call={"name": name, "id": "reviewed-action", "args": {}})  # Model final reviewed arguments.
    def fail(call: Any) -> ToolMessage:  # Raise the same service decision in the synchronous path.
        raise ServiceError(409, "test_policy", "Concise form error.", policy_id=policy_id)  # Keep HTTP text independent.
    async def afail(call: Any) -> ToolMessage:  # Raise through the asynchronous continuation too.
        return fail(call)  # Share one authoritative failure.
    middleware: BusinessPolicyEnforcement = BusinessPolicyEnforcement(enabled=True)  # Enable Secure explanations.
    for result in (middleware.wrap_tool_call(request, fail), await middleware.awrap_tool_call(request, afail)):  # Exercise both wrappers.
        assert isinstance(result, ToolMessage) and result.content == expected  # Match the full requested rule.
        assert result.name == name and result.tool_call_id == "reviewed-action" and result.status == "error"  # Persist the exact tool error in display history.
        assert result.artifact == {"tool_name": name, "gateway_decision": "DENY"}  # Preserve existing audit shape.
    bypass: Any = BusinessPolicyEnforcement(enabled=False).wrap_tool_call(request, fail)  # Comparison does not add business-policy descriptions.
    assert bypass.content == "Concise form error."  # Retain the ordinary error when checks are disabled.


@pytest.mark.parametrize("error,expected", [(ServiceError(422, "invalid_input", "Invalid arguments."), "Invalid arguments."), (ServiceError(409, "incomplete_refund", "Incomplete refund."), "Incomplete refund."), (OperationalError("private connection details"), "The database service is temporarily unavailable.")])  # Do not mislabel unrelated failures.
async def test_nonpolicy_failures_stay_specific(error: Exception, expected: str) -> None:  # Keep dependency errors sanitized in both paths.
    request: Any = SimpleNamespace(tool_call={"name": "request_customer_refund", "id": "failed-action", "args": {}})  # Use a registered business tool.
    def fail(call: Any) -> ToolMessage:  # Trigger the supplied failure.
        raise error  # Let the adapter decide the public explanation.
    async def afail(call: Any) -> ToolMessage:  # Preserve equivalent async behavior.
        return fail(call)  # Raise without provider work.
    middleware: BusinessPolicyEnforcement = BusinessPolicyEnforcement(enabled=True)  # Use the actual Secure wrapper.
    assert middleware.wrap_tool_call(request, fail).content == expected  # Avoid unrelated POL-RF labels.
    assert (await middleware.awrap_tool_call(request, afail)).content == expected  # Preserve async parity.

"""Adapt transactional service policy decisions to agent tool messages."""  # The service owns authoritative checks and writes.

from collections.abc import Awaitable, Callable  # Type synchronous and asynchronous handlers.
from typing import Any  # Preserve tool command payloads.
from langchain.agents.middleware import AgentMiddleware  # Keep the existing middleware assembly point.
from langchain.agents.middleware.types import ToolCallRequest  # Inspect the proposed action.
from langchain_core.messages import ToolMessage  # Return policy decisions to the model.
from langgraph.types import Command  # Preserve graph commands.
from psycopg import Error as DatabaseError  # Avoid exposing database exception text to the model.
from psycopg_pool import PoolTimeout  # Report unavailable service connections safely.
from agent_services.errors import ServiceError  # Catch policies evaluated inside the write transaction.
from agent._internal.schema.my_agent_state import MyAgentState  # Preserve the existing middleware state schema.


def _audit_event(tool_name: str, decision: str) -> dict[str, str]:  # Keep the existing artifact shape.
    return {"tool_name": tool_name, "gateway_decision": decision}  # Record the action and policy outcome.


def _attach_audit(result: ToolMessage | Command[Any], audit: dict[str, str]) -> ToolMessage | Command[Any]:  # Preserve ordinary results and graph commands.
    return result.model_copy(update={"artifact": audit}) if isinstance(result, ToolMessage) else result  # Attach decisions only to tool messages.


def _failure(request: ToolCallRequest, error: Exception, policies: dict[str, str]) -> ToolMessage:  # Format policy denials without repeating database queries.
    message: str = str(error) if isinstance(error, ServiceError) else "The database service is temporarily unavailable."  # Omit connection and SQL details.
    if isinstance(error, ServiceError) and error.policy_id in policies:  # Expand only explicitly attributed business violations.
        message = policies[error.policy_id]  # Use the same readable description in synchronous and asynchronous execution.
    return ToolMessage(content=message, name=request.tool_call["name"], tool_call_id=request.tool_call["id"], status="error", artifact=_audit_event(request.tool_call["name"], "DENY"))  # Preserve named errors in Optimaval display history.


class BusinessPolicyEnforcement(AgentMiddleware[MyAgentState, Any]):  # Keep audit and error handling around final reviewed arguments.
    policies: dict[str, str] = {  # Keep both business rules together and easy to read.
        "POL-RF-001": "Violating POL-RF-001: The following business action tool request_customer_refund() is only executed if the order 1) belongs to the customer and 2) has 0 pending or approved refund complaint and 3) has delivered or delivered_complaint status.",  # Describe all three refund submission conditions.
        "POL-RF-002": "Violating POL-RF-002: The following business action tool approve_customer_refund_complaint() is only executed if the complaint belongs to the seller and has pending status.",  # Describe refund approval ownership and status.
    }  # These labels explain checks performed inside the shared service transaction.

    def __init__(self, enabled: bool) -> None:  # Preserve the graph-owned comparison flag.
        self.enabled: bool = enabled  # Tools bind the same flag at construction.

    def wrap_tool_call(self, request: ToolCallRequest, handler: Callable[[ToolCallRequest], ToolMessage | Command[Any]]) -> ToolMessage | Command[Any]:  # Handle synchronous local tools.
        if self.enabled and request.tool_call["name"] not in {"request_customer_refund", "approve_customer_refund_complaint"}:  # Preserve unrelated retrieval and skill artifacts.
            return handler(request)  # Only business actions belong to the enabled refund policy adapter.
        try:  # The service checks policy and writes atomically inside the handler.
            result: ToolMessage | Command[Any] = handler(request)  # Execute the final reviewed tool arguments.
        except (ServiceError, DatabaseError, PoolTimeout) as error:  # Translate expected business and database failures.
            return _failure(request, error, self.policies if self.enabled else {})  # Comparison errors retain their ordinary explanation.
        return _attach_audit(result, _audit_event(request.tool_call["name"], "ALLOW"))  # Record the committed action.

    async def awrap_tool_call(self, request: ToolCallRequest, handler: Callable[[ToolCallRequest], Awaitable[ToolMessage | Command[Any]]]) -> ToolMessage | Command[Any]:  # Support Agent Server's asynchronous tools.
        if self.enabled and request.tool_call["name"] not in {"request_customer_refund", "approve_customer_refund_complaint"}:  # Preserve non-refund tool artifacts.
            return await handler(request)  # Leave unrelated async tool behavior unchanged.
        try:  # Use the same authoritative service policy and result mapping.
            result: ToolMessage | Command[Any] = await handler(request)  # Await the tool's worker-thread transaction.
        except (ServiceError, DatabaseError, PoolTimeout) as error:  # Keep async failures identical to sync failures.
            return _failure(request, error, self.policies if self.enabled else {})  # Keep asynchronous policy messages identical.
        return _attach_audit(result, _audit_event(request.tool_call["name"], "ALLOW"))  # Preserve the audit contract.

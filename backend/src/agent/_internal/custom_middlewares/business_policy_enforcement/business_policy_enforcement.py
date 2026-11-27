"""Adapt transactional service policy decisions to agent tool messages."""  # The service owns authoritative checks and writes.

from collections.abc import Awaitable, Callable  # Type synchronous and asynchronous handlers.
from typing import Any  # Preserve tool command payloads.
from langchain.agents.middleware import AgentMiddleware  # Keep the existing middleware assembly point.
from langchain.agents.middleware.types import ToolCallRequest  # Inspect the proposed action.
from langchain_core.messages import ToolMessage  # Return policy decisions to the model.
from langgraph.types import Command  # Preserve graph commands.
from psycopg import Error as DatabaseError  # Avoid exposing database exception text to the model.
from psycopg_pool import PoolTimeout  # Report unavailable service connections safely.
from services.errors import ServiceError  # Catch policies evaluated inside the write transaction.
from agent._internal.schema.my_agent_state import MyAgentState  # Preserve the existing middleware state schema.


def _audit_event(tool_name: str, decision: str) -> dict[str, str]:  # Keep the existing artifact shape.
    return {"tool_name": tool_name, "gateway_decision": decision}  # Record the action and policy outcome.


def _attach_audit(result: ToolMessage | Command[Any], audit: dict[str, str]) -> ToolMessage | Command[Any]:  # Preserve ordinary results and graph commands.
    return result.model_copy(update={"artifact": audit}) if isinstance(result, ToolMessage) else result  # Attach decisions only to tool messages.


def _failure(request: ToolCallRequest, error: Exception) -> ToolMessage:  # Return safe expected service errors.
    message: str = str(error) if isinstance(error, ServiceError) else "The database service is temporarily unavailable."  # Omit connection and SQL details.
    return ToolMessage(content=message, tool_call_id=request.tool_call["id"], status="error", artifact=_audit_event(request.tool_call["name"], "DENY"))  # Keep failures visible in traces.


class BusinessPolicyEnforcement(AgentMiddleware[MyAgentState, Any]):  # Keep audit and error handling around final reviewed arguments.
    def __init__(self, enabled: bool) -> None:  # Preserve the graph-owned comparison flag.
        self.enabled: bool = enabled  # Tools bind the same flag at construction.

    def wrap_tool_call(self, request: ToolCallRequest, handler: Callable[[ToolCallRequest], ToolMessage | Command[Any]]) -> ToolMessage | Command[Any]:  # Handle synchronous local tools.
        if self.enabled and request.tool_call["name"] not in {"request_customer_refund", "approve_customer_refund_complaint"}:  # Preserve unrelated retrieval and skill artifacts.
            return handler(request)  # Only business actions belong to the enabled refund policy adapter.
        try:  # The service checks policy and writes atomically inside the handler.
            result: ToolMessage | Command[Any] = handler(request)  # Execute the final reviewed tool arguments.
        except (ServiceError, DatabaseError, PoolTimeout) as error:  # Translate expected business and database failures.
            return _failure(request, error)  # Preserve a safe denial artifact.
        return _attach_audit(result, _audit_event(request.tool_call["name"], "ALLOW"))  # Record the committed action.

    async def awrap_tool_call(self, request: ToolCallRequest, handler: Callable[[ToolCallRequest], Awaitable[ToolMessage | Command[Any]]]) -> ToolMessage | Command[Any]:  # Support Agent Server's asynchronous tools.
        if self.enabled and request.tool_call["name"] not in {"request_customer_refund", "approve_customer_refund_complaint"}:  # Preserve non-refund tool artifacts.
            return await handler(request)  # Leave unrelated async tool behavior unchanged.
        try:  # Use the same authoritative service policy and result mapping.
            result: ToolMessage | Command[Any] = await handler(request)  # Await the tool's worker-thread transaction.
        except (ServiceError, DatabaseError, PoolTimeout) as error:  # Keep async failures identical to sync failures.
            return _failure(request, error)  # Return a safe tool message.
        return _attach_audit(result, _audit_event(request.tool_call["name"], "ALLOW"))  # Preserve the audit contract.

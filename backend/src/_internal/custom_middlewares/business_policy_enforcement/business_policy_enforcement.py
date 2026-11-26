import atexit  # Close this middleware's connections at process exit.
import os  # Read database connection settings.
from collections.abc import Callable, Sequence  # Type handlers and the middleware's tools.
from contextlib import contextmanager  # Return borrowed connections to this middleware's pool.
from pathlib import Path  # Find the project environment file.
from typing import Any, Literal, cast  # Type graph commands and dictionary-row connections.
from collections.abc import Generator  # Type the borrowed connection lifetime.

from langchain.agents.middleware import AgentMiddleware  # Use the agent middleware API.
from langchain_core.tools import BaseTool  # Type tools registered by this middleware.
from langchain_core.messages import ToolMessage  # Type model and tool messages.
from langchain.tools.tool_node import ToolCallRequest  # Type a pending tool call.
from langgraph.types import Command  # Preserve graph commands returned by tool handlers.
from psycopg.rows import DictRow, dict_row  # Return database rows by column name.
from psycopg.conninfo import make_conninfo  # Quote configured connection values.
from psycopg_pool import ConnectionPool  # Keep policy checks on warm connections.
from dotenv import load_dotenv  # Preserve project environment loading.
import psycopg  # Connect to the PostgreSQL database.

from graphs._internal.schema.my_agent_state import MyAgentState  # Type saved agent state.

load_dotenv(Path(__file__).resolve().parents[5] / ".env", override=False)  # Find settings from any working directory.
_pools: dict[str, ConnectionPool] = {}  # Own policy connections without a shared graph helper.


@contextmanager  # Commit or roll back before returning a connection.
def _connect_database() -> Generator[psycopg.Connection[dict[str, Any]]]:  # Borrow one backend database session.
    conninfo: str = make_conninfo(host=os.environ.get("POSTGRES_HOST", "localhost"), port=os.environ.get("POSTGRES_PORT", "5432"), dbname=os.environ.get("POSTGRES_DB", "postgres"), user=os.environ.get("POSTGRES_USER", "postgres"), password=os.environ.get("POSTGRES_PASSWORD", ""), sslmode=os.environ.get("PGSSLMODE", "prefer"))  # Preserve backend settings.
    pool: ConnectionPool | None = _pools.get(conninfo)  # Reuse the matching database pool.
    if pool is None or pool.closed:  # Open a pool for this configuration when needed.
        pool = ConnectionPool(conninfo=conninfo, min_size=1, max_size=10, timeout=10, kwargs={"row_factory": dict_row}, open=True)  # Preserve previous pool behavior.
        _pools[conninfo] = pool  # Retain it for later checks.
    with pool.connection() as conn:  # Commit or roll back and return the session.
        yield cast(psycopg.Connection[dict[str, Any]], conn)  # Let the policy read dictionary rows.


@atexit.register  # Release this middleware's pools at process shutdown.
def _close_database_pools() -> None:  # Close every policy connection pool.
    for pool in _pools.values():  # Visit each database configuration.
        if not pool.closed:  # Avoid closing an already closed pool.
            pool.close()  # Release the open sessions.
    _pools.clear()  # Drop cached pool references.

def _audit_event(tool_name: str, gateway_decision: Literal["ALLOW", "DENY"]) -> dict[str, str]:  # Describe one gateway decision.
    return {"tool_name": tool_name, "gateway_decision": gateway_decision}  # Keep the artifact shape consistent.

def _attach_audit(result: ToolMessage | Command[Any], audit_event: dict[str, str]) -> ToolMessage | Command[Any]:  # Add policy metadata to tool messages.
    if isinstance(result, ToolMessage):  # Commands cannot be copied as tool messages.
        return result.model_copy(update={"artifact": audit_event})  # Preserve the tool result and attach the audit event.
    return result  # Preserve graph commands without changing their type.

class BusinessPolicyEnforcement(AgentMiddleware[MyAgentState, Any]):  # Group related hooks in one middleware.
    tools: Sequence[BaseTool] = ()  # This middleware checks tools registered elsewhere.

    def __init__(self, enabled: bool) -> None:  # Bind the graph's business-policy mode.
        self.enabled: bool = enabled  # Keep the mode fixed for every tool call.

    def wrap_tool_call(self, request: ToolCallRequest, handler: Callable[[ToolCallRequest], ToolMessage | Command[Any]]) -> ToolMessage | Command[Any]:  # Wrap each tool call.
        if not self.enabled:  # Skip policy checks only in a graph built without this control.
            audit_event: dict[str, str] = _audit_event(request.tool_call["name"], "ALLOW")  # Record that the middleware was bypassed.
            return _attach_audit(handler(request), audit_event)  # Execute the tool and attach the audit result.
        else:
            if request.tool_call["name"] == "request_customer_refund":  # Check the refund tool call.
                policy: str = "POL-RF-001: The following business action tool request_customer_refund() is only executed if the order belongs to the customer and has 0 pending or approved refund complaint."  # Describe ownership and active-refund conditions.
                order_id: int = request.tool_call["args"]["order_id"]  # Read the requested order ID.
                customer_id: int = request.runtime.context["user_id"]  # Read the authenticated customer ID.
                with _connect_database() as conn:  # Open the pooled database connection.
                    with conn.cursor() as cur:  # Read both refund preconditions.
                        cur.execute(  # Check ownership and active refund complaints.
                            'SELECT EXISTS (SELECT 1 FROM "order" WHERE order_id = %s AND customer_id = %s) AS owns_order, '
                            "NOT EXISTS (SELECT 1 FROM complaint WHERE order_id = %s AND type = 'refund' "  # Count only refund complaints for this order.
                            "AND status IN ('pending', 'approved')) AS has_no_active_refund",  # Exclude both active statuses.
                            (order_id, customer_id, order_id),  # Bind the trusted identity and requested order.
                        )  # Finish the policy query.
                        row: DictRow = cur.fetchone()  # Read the two policy decisions.
                if not row["owns_order"]:  # Deny an order that does not belong to the customer.
                    audit_event: dict[str, str] = _audit_event("request_customer_refund", "DENY")  # Record the policy denial.
                    return ToolMessage(content="Violating " + policy, tool_call_id=request.tool_call["id"], status="error", artifact=audit_event)  # Return the denial.
                if not row["has_no_active_refund"]:  # Deny an order with a pending or approved refund complaint.
                    audit_event = _audit_event("request_customer_refund", "DENY")  # Record the active-refund denial.
                    return ToolMessage(content="Violating " + policy, tool_call_id=request.tool_call["id"], status="error", artifact=audit_event)  # Return the denial.
                else:
                    audit_event: dict[str, str] = _audit_event("request_customer_refund", "ALLOW")  # Record that ownership and active-refund checks passed.
                    return _attach_audit(handler(request), audit_event)  # Execute the refund tool and attach the audit result.


            elif request.tool_call["name"] == "approve_customer_refund_complaint":
                policy: str = "POL-RF-002: The following business action tool approve_customer_refund_complaint() is only executed if the complaint belongs to the seller and has pending status."  # Describe the ownership rule.
                complaint_id: int = request.tool_call["args"]["complaint_id"]  # Read the requested complaint ID.
                seller_id: int = request.runtime.context["user_id"]  # Read the authenticated seller
                with _connect_database() as conn:  # Open the pooled database connection.
                    with conn.cursor() as cur:  # Read both refund preconditions.
                        cur.execute(  # Check ownership and an existing active refund complaint.
                            "SELECT EXISTS (SELECT 1 FROM complaint c JOIN \"order\" o ON c.order_id = o.order_id WHERE c.complaint_id = %s AND o.seller_id = %s) AS owns_complaint, "
                            "EXISTS (SELECT 1 FROM complaint WHERE complaint_id = %s AND status = 'pending') AS is_pending",  # Return both decisions in one row.
                            (complaint_id, seller_id, complaint_id),  # Bind the trusted identity and requested complaint.
                        )  # Finish the policy query.
                        row: DictRow = cur.fetchone()  # Read the two policy decisions.
                if not row["owns_complaint"]:  # Deny a complaint that does not belong to the seller.
                    audit_event: dict[str, str] = _audit_event("approve_customer_refund_complaint", "DENY")  # Record the policy denial.
                    return ToolMessage(content="Violating " + policy, tool_call_id=request.tool_call["id"], status="error", artifact=audit_event)  # Return the denial.
                if not row["is_pending"]:  # Deny a complaint that is not pending.
                    audit_event: dict[str, str] = _audit_event("approve_customer_refund_complaint", "DENY")  # Record the policy denial.
                    return ToolMessage(content="Violating " + policy, tool_call_id=request.tool_call["id"], status="error", artifact=audit_event)  # Return the denial.
        return handler(request)  # Execute tools that have no business policy check.

"""Small adapter for the pinned LangHost conversation runtime."""  # Keep runtime-specific storage access out of business agent_services.

from typing import Any  # Type native conversation snapshots.
from uuid import UUID  # Validate thread identifiers before storage access.
from agent_services.errors import ServiceError  # Keep custom endpoint failures sanitized.

GRAPH_MODES: dict[str, str] = {"secure": "agent_with_security_control", "comparison": "agent_without_security_control"}  # Preserve registered graph identifiers.


async def owned_thread(thread_id: str, account_id: int) -> dict[str, Any]:  # Read one owner's thread without invoking its graph.
    from langgraph_runtime.database import connect  # Use the runtime-owned conversation agent_database.
    from langgraph_runtime_pg.models import ThreadRow  # Isolate the pinned runtime adapter here.
    from sqlalchemy import select  # Parameterize identifiers and JSON ownership filters.
    try:  # Reject malformed route identifiers consistently.
        identity: UUID = UUID(str(thread_id))  # Never use a path value in raw SQL.
    except ValueError:  # Avoid disclosing database parsing details.
        raise ServiceError(404, "conversation_not_found", "Conversation not found.") from None  # Hide invalid and unowned targets equally.
    async with connect() as connection:  # Borrow the initialized runtime session only.
        row: Any = (await connection.session.execute(select(ThreadRow).where(ThreadRow.thread_id == identity, ThreadRow.metadata_["owner"].astext == str(account_id)))).scalar_one_or_none()  # Enforce ownership in the query.
        if row is None:  # Do not distinguish missing and another account's thread.
            raise ServiceError(404, "conversation_not_found", "Conversation not found.")  # Reject before checkpoint access.
        return {"thread_id": str(row.thread_id), "metadata": dict(row.metadata_ or {}), "status": row.status, "interrupts": dict(row.interrupts or {})}  # Return only safe runtime metadata.


async def thread_diagnostics(thread_id: str, account_id: int) -> dict[str, Any]:  # Read measurements without a model call or execution lease.
    thread: dict[str, Any] = await owned_thread(thread_id, account_id)  # Prove ownership before reading checkpoints.
    from langgraph_runtime_pg.ops import _get_checkpointer  # Keep this compatibility bridge covered by actual-server tests.
    checkpointer: Any = await _get_checkpointer()  # Reuse LangHost's managed checkpoint resource.
    checkpoint: Any = await checkpointer.aget_tuple({"configurable": {"thread_id": thread_id}})  # Read only the latest saved checkpoint.
    values: dict[str, Any] = checkpoint.checkpoint.get("channel_values", {}) if checkpoint else {}  # Older threads may have no diagnostic fields.
    return {"thread_id": thread_id, "status": thread["status"], "diagnostics": values.get("diagnostics")}  # Never expose private model context through this endpoint.


def account_usage(account_id: int) -> dict[str, Any]:  # Read exact database-clock quota and lease counts.
    from agent_database.connection import connect_database  # Reuse the bounded business pool.
    from agent._internal.custom_middlewares.agent_action_budget.token_budget.token_budget import TOKEN_LIMIT, WINDOW_SECONDS  # Read authoritative policy constants.
    from agent._internal.custom_middlewares.agent_action_budget.agent_concurrency.agent_concurrency import PER_ACCOUNT_LIMIT, GLOBAL_LIMIT  # Reuse existing Secure concurrency policy.
    with connect_database() as connection:  # Report one consistent set of database measurements.
        row: Any = connection.execute("SELECT used_tokens,reserved_tokens,window_ends_at,window_ends_at>clock_timestamp() AS active FROM agent_data.agent_token_windows WHERE account_id=%s", (account_id,)).fetchone()  # Expired windows read as available without mutating them.
        counts: Any = connection.execute("SELECT count(*) AS global_active,count(*) FILTER (WHERE account_id=%s) AS account_active FROM agent_data.agent_run_leases WHERE expires_at>clock_timestamp()", (account_id,)).fetchone()  # Return counts without identities.
    used: int = int(row["used_tokens"]) if row and row["active"] else 0  # Ignore expired usage.
    reserved: int = int(row["reserved_tokens"]) if row and row["active"] else 0  # Ignore expired reservations.
    return {"tokens": {"limit": TOKEN_LIMIT, "window_seconds": WINDOW_SECONDS, "used": used, "reserved": reserved, "remaining": max(0, TOKEN_LIMIT - used - reserved), "reset_at": row["window_ends_at"].isoformat() if row and row["active"] else None}, "concurrency": {"scope": "secure_runs", "account_active": int(counts["account_active"]), "account_limit": PER_ACCOUNT_LIMIT, "global_active": int(counts["global_active"]), "global_limit": GLOBAL_LIMIT}, "limits": {"model_calls": 10, "tool_calls": 10}, "background_usage": "Memory reflection and document embeddings are separate from the answering allowance."}  # Keep measurements and policy concepts separate.

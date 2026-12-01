"""Serialize server-created custom users in the pinned PostgreSQL run queue."""  # Preserve trusted identity and role across background execution.

import json  # Use SQLAlchemy's documented JSON serializer option.
from contextvars import ContextVar  # Carry public preferences around the older API's graph factory call.
from typing import Any  # Type nested runtime JSON values.

run_options: ContextVar[dict[str, Any] | None] = ContextVar("langhost_run_options", default=None)  # Keep queued requests isolated by task.


def runtime_json(value: Any) -> str:  # Serialize only the additional server-owned user type.
    from langgraph_api.auth.custom import ProxyUser  # Import after Agent Server environment selection.
    def default(item: Any) -> dict[str, Any]:  # Reject arbitrary unsupported objects instead of converting them to strings.
        if isinstance(item, ProxyUser):  # The authentication hook already verified this object.
            return item.model_dump()  # Preserve identity, authentication state, and custom role fields.
        raise TypeError(f"Unsupported runtime JSON value: {type(item).__name__}")  # Keep serialization fail-closed.
    return json.dumps(value, default=default)  # The worker normalizes the persisted user mapping on dequeue.

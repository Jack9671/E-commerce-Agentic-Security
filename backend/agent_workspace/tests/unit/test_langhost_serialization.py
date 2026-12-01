"""Preserve verified custom identity while rejecting unsupported queue values."""  # Never accept client-provided identity fields.

import json  # Inspect the serialized queue payload.
import os  # Supply inert server import settings without reading real credentials.
import pytest  # Require strict serialization failures.
from agent_services.langhost_compat import runtime_json  # Test the narrow persistence adapter.


@pytest.fixture(autouse=True)  # Native server type imports require configuration but do not connect here.
def server_import_settings(monkeypatch: pytest.MonkeyPatch) -> None:  # Keep the serializer checks independent of Docker.
    monkeypatch.setenv("REDIS_URI", os.environ.get("REDIS_URI", "redis://127.0.0.1:1/15"))  # Use an inert loopback address when not running integration tests.
    monkeypatch.setenv("DATABASE_URI", os.environ.get("DATABASE_URI", "postgresql://unused:unused@127.0.0.1:1/project_a_test_unused"))  # Import without a remote fallback.
    monkeypatch.setenv("LANGGRAPH_RUNTIME_EDITION", "pg")  # Match the selected deployment runtime.


def test_verified_role_survives_queue_serialization() -> None:  # A background run needs the same role as its accepting request.
    pytest.importorskip("langgraph_api")  # Keep basic package-only environments supported.
    from langgraph_api.auth.custom import DotDict, ProxyUser, normalize_user  # Reuse the server's actual identity types.
    user = ProxyUser(DotDict({"identity":"121", "role":"customer", "is_authenticated":True}))  # Model a server-verified custom login.
    payload: dict = json.loads(runtime_json({"langgraph_auth_user":user}))  # Persist and restore JSON as the queue does.
    restored = normalize_user(payload["langgraph_auth_user"])  # Reuse the worker's normal identity reconstruction.
    assert restored.identity == "121" and restored["role"] == "customer"  # Never lose the role or substitute another identity.
    assert restored.is_authenticated  # Preserve authenticated execution.


def test_arbitrary_queue_objects_are_rejected() -> None:  # Avoid a permissive default=str fallback.
    with pytest.raises(TypeError, match="Unsupported runtime JSON"):
        runtime_json({"unexpected":object()})  # Fail before writing an invalid run record.

"""Verify graceful shutdown drains real delayed reflection jobs."""  # Keep extraction and embedding dependencies local.

from functools import lru_cache  # Match the cached store's cleanup interface.
import secrets  # Use a fresh test-only signing key.
from types import SimpleNamespace  # Supply explicit trusted local context.
from typing import Any  # Type synthetic reflection payloads.
from fastapi.testclient import TestClient  # Exercise the actual application lifespan.
from langchain_core.messages import HumanMessage  # Supply a minimal completed conversation.
from langgraph.store.memory import InMemoryStore  # Avoid PostgreSQL and provider dependencies.


def test_shutdown_drains_pending_memory(monkeypatch: Any) -> None:  # Finish delayed jobs before stores close.
    from api.app import app  # Use the deployed custom application's lifecycle.
    from agent._internal.custom_middlewares.long_term_memory import long_term_memory as memory  # Use production scheduling and executor shutdown.
    monkeypatch.setenv("APP_JWT_SECRET", secrets.token_urlsafe(48))  # Isolate startup from local credentials.
    completed: list[int] = []  # Observe only synthetic account identifiers.
    @lru_cache(maxsize=1)  # Preserve the store getter's shutdown contract.
    def store() -> InMemoryStore:  # Provide a local store for the real ReflectionExecutor.
        return InMemoryStore()  # Avoid embedding or vector setup calls.
    def reflect(payload: dict[str, Any]) -> None:  # Replace only the provider-dependent extraction operation.
        completed.append(payload["account_id"])  # Record actual delayed executor completion.
    memory.close_long_term_memory_executor()  # Begin without a cached executor from another check.
    monkeypatch.setattr(memory, "get_long_term_memory_store", store)  # Keep the real executor with a local store.
    monkeypatch.setattr(memory, "_reflect_long_term_memory", reflect)  # Avoid external extraction and embedding calls.
    monkeypatch.setattr(memory, "get_config", lambda: {"configurable": {"thread_id": "logout-thread"}})  # Supply a deterministic conversation identifier.
    monkeypatch.setattr(memory, "REFLECTION_DELAY_SECONDS", 0.1)  # Keep the test fast while retaining delayed execution.
    runtime: Any = SimpleNamespace(context={"user_id": 101, "longterm_memory_middleware_enabled": True})  # Represent already accepted authenticated work.
    with TestClient(app) as client:  # Start the production application lifespan.
        assert client.get("/api/health").status_code == 200  # Open a normal client request.
        memory.LongTermMemoryMiddleware(enabled=True, redact_pii=True).after_agent({"messages": [HumanMessage(content="A completed turn")]}, runtime)  # Queue memory through the production hook.
    assert completed == [101]  # Drain the pending job after the client closes and before shutdown returns.

"""Bridge the published LangHost 0.11.1 custom-app lifespan ordering bug."""  # Remove this bridge when the pinned release includes the upstream fix.

from typing import Any  # Type the wrapped middleware instance.
from functools import wraps  # Preserve the SQLAlchemy engine factory signature.
from collections.abc import AsyncIterator  # Preserve streaming cleanup on completion or cancellation.
from contextlib import aclosing  # Close the wrapped generator before releasing its task-local preferences.
from starlette.types import Receive, Scope, Send  # Preserve the ASGI call contract.
from langgraph_api.middleware.ensure_store import EnsureStoreAccessible  # Patch only the middleware that runs before startup.
from langgraph_runtime_pg import database as runtime_database  # Configure serialization before the runtime opens its engine.
from agent_services.langhost_compat import run_options, runtime_json  # Preserve authenticated users and public preferences across the older API.

_original_call = EnsureStoreAccessible.__call__  # Keep normal request store scoping unchanged.


async def store_after_startup(self: Any, scope: Scope, receive: Receive, send: Send) -> None:  # Let startup initialize the store before request access.
    if scope["type"] == "lifespan":  # A startup/shutdown handshake has no request store yet.
        await self.app(scope, receive, send)  # Reach the real server and custom application lifespans.
        return  # Skip request-specific context setup for this handshake.
    await _original_call(self, scope, receive, send)  # Preserve the upstream middleware for HTTP and WebSocket requests.


EnsureStoreAccessible.__call__ = store_after_startup  # Install before the upstream server creates its middleware stack.

_original_engine = runtime_database.create_async_engine  # Keep all runtime pool and SSL settings unchanged.


@wraps(_original_engine)  # Preserve the standard SQLAlchemy constructor contract.
def engine_with_custom_users(*arguments: Any, **options: Any) -> Any:  # Bridge the published runtime's unsupported ProxyUser JSON value.
    options["json_serializer"] = runtime_json  # Persist the verified role as well as account identity.
    return _original_engine(*arguments, **options)  # Let SQLAlchemy own the normal engine lifecycle.


runtime_database.create_async_engine = engine_with_custom_users  # Apply only to LangHost's conversation engine.

from langgraph_api.server import app  # Export the stock server with its real auth, routes, and merged lifespans.
from langgraph_api import worker  # Bind options only while the dequeued run actually streams.

_original_stream = worker.astream_state  # Keep the official graph/checkpoint streaming implementation.


@wraps(_original_stream)  # Preserve the worker callback contract.
async def stream_with_options(run: Any, *arguments: Any, **options: Any) -> AsyncIterator[Any]:  # API 0.11.1 creates factory runtimes without their request context.
    scope = run_options.set(run["kwargs"].get("context") or {})  # Carry raw preferences so the factory can validate extra identity fields too.
    try:  # Always clear the fallback when a run exits.
        async with aclosing(_original_stream(run, *arguments, **options)) as stream:  # Execute and close the original stream with the same parameters.
            async for event in stream:  # Retain original checkpoint and lease cleanup on cancellation.
                yield event  # Preserve streaming event shapes.
    finally:  # Clear preferences on success, failure, cancellation, and review interruption.
        run_options.reset(scope)  # Do not leak one account's preferences into another run.


worker.astream_state = stream_with_options  # Apply only inside the pinned LangHost entrypoint.


from langgraph_runtime_pg.ops import Assistants  # Filter stale assistant registrations without deleting saved runtime data.
from langgraph_sdk import Auth  # Use the native safe error type.


def single_graph_catalog(original: Any) -> Any:  # Apply the same graph restriction to search and count.
    @wraps(original)  # Preserve the pinned static method contract.
    async def restricted(connection: Any, *arguments: Any, **options: Any) -> Any:  # Keep native pagination and filtering intact.
        graph_id: Any = options.get("graph_id")  # Respect explicit graph filters only when supported.
        if graph_id not in (None, "agent_with_security_control"):  # Never expose the retired persisted assistant.
            raise Auth.exceptions.HTTPException(status_code=404, detail="Assistant not found.")  # Return a safe native failure.
        options["graph_id"] = "agent_with_security_control"  # Search only the installed application graph.
        return await original(connection, *arguments, **options)  # Preserve ownership hooks and native response shapes.
    return restricted  # Keep registration data physically untouched.


Assistants.search = staticmethod(single_graph_catalog(Assistants.search))  # Hide retired default assistants from discovery.
Assistants.count = staticmethod(single_graph_catalog(Assistants.count))  # Keep pagination totals consistent.

"""Compose independent traditional and agent packages for LangHost."""  # No business implementation belongs here.
from collections.abc import AsyncIterator  # Type the shared process lifecycle.
from contextlib import AsyncExitStack, asynccontextmanager  # Enter and close both package lifespans.
from fastapi import FastAPI  # Preserve custom API documentation.
from traditional_api import bootstrap as traditional  # Import only the traditional public interface.
from agent_api import bootstrap as agent  # Import only the agent public interface.


@asynccontextmanager  # Let LangHost own the combined application lifetime.
async def lifespan(application: FastAPI) -> AsyncIterator[None]:  # Keep package resources independently owned.
    async with AsyncExitStack() as stack:  # Shutdown in reverse order so agent work drains first.
        await stack.enter_async_context(traditional.lifespan(application))  # Validate traditional identity settings.
        await stack.enter_async_context(agent.lifespan(application))  # Retain accepted agent background work.
        yield  # Serve both route groups through one origin.


app: FastAPI = FastAPI(title="Project A combined application API", docs_url="/api/docs", swagger_ui_oauth2_redirect_url="/api/docs/oauth2-redirect", openapi_url="/api/openapi.json", redoc_url=None, lifespan=lifespan)  # Native graph documentation remains in LangHost.
traditional.register_routes(app)  # Register traditional and compatibility endpoints.
agent.register_routes(app)  # Register agent-owned management endpoints.


def close_resources() -> None:  # Public compatibility hook for guarded test and operator cleanup.
    agent.close_resources()  # Drain agent work before releasing business connections.
    traditional.close_resources()  # Close only traditional-owned pools.

"""Serve deterministic form actions alongside Agent Server's graph APIs."""  # Avoid constructing provider clients here.

import asyncio  # Drain blocking resources outside the event loop.
import logging  # Report safe failure categories.
import sys  # Avoid starting feature modules during shutdown.
from collections.abc import AsyncIterator  # Type the process lifespan.
from contextlib import asynccontextmanager  # Own jobs independently of browser sessions.
from typing import Any  # Type safe errors and service results.
from fastapi import Depends, FastAPI, Request  # Define routes and identity dependencies.
from fastapi.exceptions import RequestValidationError  # Avoid echoing credential inputs.
from fastapi.responses import JSONResponse  # Return stable application failures.
from agent_api.dependencies import current_account  # Share bearer authentication with traditional storefront routes.
from agent_api.optimaval import router as optimaval_router  # Mount protected agent-management endpoints.
from psycopg import Error as DatabaseError  # Hide database statements and connection details.
from psycopg_pool import PoolTimeout  # Handle unavailable connections consistently.
from agent_database.connection import close_database_pools  # Close service connections last.
from agent_services.authentication import token_settings  # Share authentication across interfaces.
from agent_services.errors import ServiceError  # Translate expected failures.

_logger: logging.Logger = logging.getLogger(__name__)  # Never log credential values.


def close_resources() -> None:  # Drain accepted memory work before closing stores.
    features: tuple[tuple[str, tuple[str, ...]], ...] = (  # Keep shutdown order explicit.
        ("agent._internal.custom_middlewares.long_term_memory.long_term_memory", ("close_long_term_memory_executor", "close_long_term_memory_store")),  # Finish queued reflections first.
        ("agent._internal.custom_middlewares.search_toolkit.tools", ("close_search_store", "close_reader_pools")),  # Close retrieval resources.
        ("agent._internal.custom_middlewares.agent_action_budget.token_budget.token_budget", ("close_token_budget_pool",)),  # Close quota connections.
        ("agent._internal.custom_middlewares.agent_action_budget.agent_concurrency.agent_concurrency", ("close_agent_concurrency_pool",)),  # Close lease connections.
    )  # Complete the feature list.
    for module_name, functions in features:  # Visit only loaded modules.
        module: Any = sys.modules.get(module_name)  # Avoid initializing clients during cleanup.
        if module is not None:  # Close resources owned by an active feature.
            for function_name in functions:  # Respect executor-before-store ordering.
                getattr(module, function_name)()  # Drain or close the feature.
    close_database_pools()  # Release service connections afterward.


@asynccontextmanager  # Let Agent Server own resources beyond a single request.
async def lifespan(application: FastAPI) -> AsyncIterator[None]:  # Validate signing configuration and drain on shutdown.
    token_settings()  # Refuse an authenticated deployment without a signing secret.
    try:  # Retain process-owned jobs while requests come and go.
        yield  # Logging out does not exit this lifespan.
    finally:  # Finish pending memory work before stores close.
        await asyncio.to_thread(close_resources)  # Keep draining outside the event loop.


app: FastAPI = FastAPI(title="Optimaval management API", docs_url="/api/docs", swagger_ui_oauth2_redirect_url="/api/docs/oauth2-redirect", openapi_url="/api/openapi.json", redoc_url=None, lifespan=lifespan)  # Preserve Agent Server's native documentation routes.


@app.exception_handler(ServiceError)  # Return safe expected failures.
async def service_error_handler(request: Request, error: ServiceError) -> JSONResponse:  # Map policy and authentication errors.
    headers: dict[str, str] = {"WWW-Authenticate": "Bearer"} if error.status_code == 401 else {}  # Identify the required authorization scheme.
    return JSONResponse(status_code=error.status_code, content={"detail": {"code": error.code, "message": str(error)}}, headers=headers)  # Omit internal details.


@app.exception_handler(DatabaseError)  # Sanitize unexpected database failures.
@app.exception_handler(PoolTimeout)  # Handle unavailable pools similarly.
async def database_error_handler(request: Request, error: Exception) -> JSONResponse:  # Return a temporary dependency failure.
    _logger.error("Application database operation failed: %s", type(error).__name__)  # Log the class without connection details.
    return JSONResponse(status_code=503, content={"detail": {"code": "database_unavailable", "message": "The database service is temporarily unavailable."}})  # Permit later retries.


@app.exception_handler(RequestValidationError)  # Avoid reflecting passwords in validation responses.
async def validation_error_handler(request: Request, error: RequestValidationError) -> JSONResponse:  # Retain useful error locations only.
    errors: list[dict[str, Any]] = [{"loc": item["loc"], "msg": item["msg"], "type": item["type"]} for item in error.errors()]  # Drop raw inputs and contexts.
    return JSONResponse(status_code=422, content={"detail": errors})  # Preserve the standard validation status.


@app.get("/api/health")  # Retain the existing health endpoint.
def health_check() -> dict[str, str]:  # Report liveness without provider calls.
    return {"status": "healthy"}  # Preserve the existing response.


from agent_api.optimaval import router as optimaval_router  # Agent management remains owned by this package.
app.include_router(optimaval_router)  # Keep native conversation APIs in LangHost.


def register_routes(application: FastAPI) -> None:  # Public composition interface; no team imports the other.
    application.include_router(optimaval_router)  # Register the owning team's declared endpoints.
    application.exception_handlers.update(app.exception_handlers)  # Preserve safe package-local error translation.


def create_app() -> FastAPI:  # Expose the independently runnable FastAPI application.
    return app  # Its lifespan owns only this team's resources.

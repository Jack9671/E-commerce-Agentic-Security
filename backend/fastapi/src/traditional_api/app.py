"""Serve deterministic form actions alongside Agent Server's graph APIs."""  # Avoid constructing provider clients here.

import asyncio  # Drain blocking resources outside the event loop.
import logging  # Report safe failure categories.
import os  # Read standalone CORS settings.
import json  # Parse the explicit origin policy.
from fastapi.middleware.cors import CORSMiddleware  # Support independent frontend development.
from collections.abc import AsyncIterator  # Type the process lifespan.
from contextlib import asynccontextmanager  # Own jobs independently of browser sessions.
from typing import Any  # Type safe errors and service results.
from fastapi import APIRouter, Depends, FastAPI, Request  # Define routes and identity dependencies.
from fastapi.routing import APIRoute  # Register endpoints without nesting the standalone lifespan.
from fastapi.exceptions import RequestValidationError  # Avoid echoing credential inputs.
from fastapi.responses import JSONResponse  # Return stable application failures.
from traditional_api.dependencies import current_account  # Share bearer authentication with traditional storefront routes.
from traditional_api.commerce import router as commerce_router  # Mount all 32 traditional endpoints.
from psycopg import Error as DatabaseError  # Hide database statements and connection details.
from psycopg_pool import PoolTimeout  # Handle unavailable connections consistently.
from traditional_api.models import ApprovalRequest, ApprovalResponse, LoginRequest, LoginResponse, RefundRequest, RefundResponse, SignupRequest  # Declare public contracts.
from traditional_database.connection import close_database_pools  # Close service connections last.
from traditional_services.authentication import Account, login, signup, token_settings, verify_authorization  # Share authentication across interfaces.
from traditional_services.errors import ServiceError  # Translate expected failures.
from traditional_services.refunds import approve_customer_refund_complaint, request_customer_refund  # Execute forms without model calls.

_logger: logging.Logger = logging.getLogger(__name__)  # Never log credential values.


def close_resources() -> None:  # Close only resources owned by the traditional team.
    close_database_pools()  # Never inspect or drain agent modules.


@asynccontextmanager  # Let Agent Server own resources beyond a single request.
async def lifespan(application: FastAPI) -> AsyncIterator[None]:  # Validate signing configuration and drain on shutdown.
    token_settings()  # Refuse an authenticated deployment without a signing secret.
    try:  # Retain process-owned jobs while requests come and go.
        yield  # Logging out does not exit this lifespan.
    finally:  # Finish pending memory work before stores close.
        await asyncio.to_thread(close_resources)  # Keep draining outside the event loop.


app: FastAPI = FastAPI(title="Project A traditional API", docs_url="/api/docs", swagger_ui_oauth2_redirect_url="/api/docs/oauth2-redirect", openapi_url="/api/openapi.json", redoc_url=None, lifespan=lifespan)  # Preserve Agent Server's native documentation routes.
app.add_middleware(CORSMiddleware, allow_origins=json.loads(os.environ.get("CORS_CONFIG", "{}")).get("allow_origins", ["http://127.0.0.1:5173", "http://localhost:5173"]), allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"], allow_headers=["Authorization", "Content-Type", "Accept"])  # The combined runtime uses LangHost's outer CORS policy.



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


@app.post("/api/auth/signup", response_model=Account, response_model_exclude_none=True, status_code=201)  # Keep account registration public.
def signup_endpoint(body: SignupRequest) -> Account:  # Create the complete account aggregate.
    return signup(**body.model_dump(exclude={"password"}), password=body.password.get_secret_value())  # Hash credentials without tracing them.


@app.post("/api/auth/login", response_model=LoginResponse, response_model_exclude_none=True)  # Keep login public.
def login_endpoint(body: LoginRequest) -> dict[str, Any]:  # Verify credentials directly.
    return login(email=str(body.email), password=body.password.get_secret_value())  # Issue a short-lived application token.


@app.post("/api/request_customer_refund", response_model=RefundResponse, status_code=201)  # Register the protected customer form endpoint.
def refund_endpoint(body: RefundRequest, account: Account = Depends(current_account)) -> dict[str, Any]:  # Obtain identity from authentication.
    return request_customer_refund(account_id=account.account_id, role=account.role, **body.model_dump())  # Always enforce policy.


@app.post("/api/approve_customer_refund_complaint", response_model=ApprovalResponse)  # Register the protected seller form endpoint.
def approval_endpoint(body: ApprovalRequest, account: Account = Depends(current_account)) -> dict[str, Any]:  # Obtain seller identity from authentication.
    return approve_customer_refund_complaint(account_id=account.account_id, role=account.role, **body.model_dump())  # Commit approval and credit atomically.


app.include_router(commerce_router)  # Keep compatibility routes and native server routes intact.



def register_routes(application: FastAPI) -> None:  # Public composition interface; no team imports the other.
    router: APIRouter = APIRouter()  # Composition owns entry and exit of the package lifespan.
    router.routes.extend(route for route in app.router.routes if isinstance(route, APIRoute))  # Exclude standalone documentation routes.
    application.include_router(router)  # Register compatibility endpoints without standalone lifespan nesting.
    application.include_router(commerce_router)  # FastAPI 0.140 stores included routers separately from APIRoute objects.
    application.exception_handlers.update(app.exception_handlers)  # Preserve safe package-local error translation.


def create_app() -> FastAPI:  # Expose the independently runnable FastAPI application.
    return app  # Its lifespan owns only this team's resources.

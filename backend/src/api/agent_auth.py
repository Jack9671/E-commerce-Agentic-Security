"""Authenticate graph requests and isolate resources by account ownership."""  # Reuse the form API's token verifier.

import asyncio  # Keep database-backed token verification outside the event loop.
from typing import Any  # Type mutable authorization payloads.
from langgraph_sdk import Auth  # Configure Agent Server authentication and resource authorization.
from psycopg import Error as DatabaseError  # Sanitize failed identity lookups.
from psycopg_pool import PoolTimeout  # Handle unavailable authentication database connections.
from services.authentication import Account, verify_authorization  # Resolve current account identity.
from services.errors import ServiceError  # Translate invalid application tokens.

auth: Auth = Auth()  # Export the configured Agent Server auth object.


@auth.authenticate  # Verify every protected Agent Server request.
async def authenticate(authorization: str | None) -> dict[str, Any]:  # Accept the same bearer credential as form endpoints.
    try:  # Keep identity verification identical across entry points.
        account: Account = await asyncio.to_thread(verify_authorization, authorization)  # Read the verified account and current role.
    except ServiceError as error:  # Translate invalid credentials into Agent Server's auth error type.
        raise Auth.exceptions.HTTPException(status_code=error.status_code, detail=str(error)) from None  # Expose only safe messages.
    except (DatabaseError, PoolTimeout):  # Never expose database connection errors through authentication.
        raise Auth.exceptions.HTTPException(status_code=503, detail="The authentication service is temporarily unavailable.") from None  # Return only a safe dependency failure.
    return {"identity": str(account.account_id), "is_authenticated": True, "role": account.role}  # Never return password hashes or access tokens.


@auth.on  # Deny unhandled administrative resources by default.
async def deny_unhandled(ctx: Auth.types.AuthContext, value: dict[str, Any]) -> bool:  # Restrict direct stores, crons, and administrative assistant changes.
    return False  # Require an explicit resource-specific rule.


@auth.on.threads  # Scope all conversation and run operations to their account.
async def own_threads(ctx: Auth.types.AuthContext, value: dict[str, Any]) -> dict[str, str] | bool:  # Prevent cross-account conversation reuse.
    if ctx.action == "update":  # Raw checkpoint or metadata changes could bypass graph controls.
        return False  # Require normal runs and review/resume commands instead.
    if ctx.action in {"create", "create_run"}:  # Tag resources when accepting new work.
        value.setdefault("metadata", {})["owner"] = ctx.user.identity  # Overwrite client-authored ownership metadata.
    return {"owner": ctx.user.identity}  # Apply the same ownership filter to reads, searches, deletion, and runs.


@auth.on.assistants.read  # Let authenticated users inspect either registered graph.
@auth.on.assistants.search  # Let authenticated users discover both default assistants.
async def read_assistants(ctx: Auth.types.AuthContext, value: dict[str, Any]) -> bool:  # Assistant creation and mutation remain denied.
    return True  # Both registered variants are intentionally available to every signed-in account.

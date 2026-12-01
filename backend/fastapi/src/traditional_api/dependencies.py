"""Share the same bearer verifier across all traditional endpoints."""  # Keep public login and signup independent of authentication.

from fastapi import Depends, Request  # Resolve authentication and narrow empty-body contracts.
from fastapi.exceptions import RequestValidationError  # Keep rejection in the standard validation envelope.
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer  # Document the bearer header.
from traditional_services.authentication import Account, verify_authorization  # Reuse graph authentication identity.


def current_account(credentials: HTTPAuthorizationCredentials | None = Depends(HTTPBearer(auto_error=False))) -> Account:  # Run blocking database verification in a worker thread.
    authorization: str | None = f"{credentials.scheme} {credentials.credentials}" if credentials is not None else None  # Preserve the documented header format.
    return verify_authorization(authorization)  # Resolve the current database role.


async def no_request_body(request: Request) -> None:  # Reject undeclared payment or identity fields on bodyless actions.
    if (await request.body()).strip():  # A bodyless contract accepts no JSON fields.
        raise RequestValidationError([{"loc": ("body",), "msg": "This endpoint does not accept a request body.", "type": "extra_forbidden"}])  # Return sanitized HTTP 422.

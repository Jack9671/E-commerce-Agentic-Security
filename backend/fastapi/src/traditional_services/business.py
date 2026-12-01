"""Small shared helpers for deterministic business traditional_services."""  # Keep FastAPI and graph runtime objects out of transactions.

from decimal import Decimal  # Preserve money exactly.
from typing import Any  # Describe dictionary rows.
from psycopg import Connection  # Type borrowed database sessions.
from traditional_services.authentication import Account  # Use verified application identity.
from traditional_services.errors import ServiceError  # Return safe, documented failures.

SHIPPING_FEE: Decimal = Decimal("30000.00")  # Apply shipping once per order.


def require_role(account: Account, role: str) -> None:  # Enforce the requested portal.
    if account.role != role:  # Never trust a body-supplied role.
        raise ServiceError(403, "wrong_role", f"This endpoint is restricted to {role} accounts.")  # Reject before database access.


def seller_store(connection: Connection[Any], account_id: int) -> int:  # Resolve current store ownership inside the operation's transaction.
    database_role(connection, account_id, "seller")  # Hold the current account role stable through the operation.
    row: Any = connection.execute("SELECT store_id FROM public.seller WHERE seller_id=%s", (account_id,)).fetchone()  # Read the authoritative relationship.
    if row is None:  # Refuse an incomplete seller aggregate.
        raise ServiceError(404, "store_not_found", "Seller store not found.")  # Do not invent a store identifier.
    return row["store_id"]  # Return the database-owned store.


def database_role(connection: Connection[Any], account_id: int, role: str) -> None:  # Recheck role inside the same transaction as a protected write.
    row: Any = connection.execute("SELECT role FROM public.account WHERE account_id=%s FOR SHARE", (account_id,)).fetchone()  # Prevent role changes until the transaction finishes.
    if row is None:  # Reject an account removed after token verification.
        raise ServiceError(401, "invalid_token", "A valid access token is required.")  # Do not perform orphan writes.
    if row["role"] != role:  # Never rely solely on an earlier dependency read.
        raise ServiceError(403, "wrong_role", f"This endpoint is restricted to {role} accounts.")  # Keep current role authoritative.


def profile(account_id: int) -> dict[str, Any]:  # Return the complete public profile without password hashes.
    from traditional_database.connection import connect_database  # Avoid constructing any clients at import time.
    with connect_database() as connection:  # Read role-specific records consistently.
        row: Any = connection.execute("SELECT a.account_id,a.name,a.email,a.role,c.customer_id,c.wallet_balance_vnd,s.seller_id,s.store_id,t.name AS store_name FROM public.account a LEFT JOIN public.customer c ON c.customer_id=a.account_id LEFT JOIN public.seller s ON s.seller_id=a.account_id LEFT JOIN public.store t ON t.store_id=s.store_id WHERE a.account_id=%s", (account_id,)).fetchone()  # Exclude all credential columns.
    if row is None:  # Handle deletion between verification and this read.
        raise ServiceError(401, "invalid_token", "A valid access token is required.")  # Clear stale browser identity.
    if (row["role"] == "customer" and row["customer_id"] is None) or (row["role"] == "seller" and row["store_id"] is None):  # Reject partial legacy records.
        raise ServiceError(409, "incomplete_account", "The account profile is incomplete.")  # Never issue an apparently usable profile.
    return row  # Preserve nullable role-irrelevant fields.


def wallet(connection: Connection[Any], customer_id: int) -> Decimal:  # Serialize all money changes for the customer.
    row: Any = connection.execute("SELECT wallet_balance_vnd FROM public.customer WHERE customer_id=%s FOR NO KEY UPDATE", (customer_id,)).fetchone()  # Serialize money without blocking checkout foreign-key references.
    if row is None or row["wallet_balance_vnd"] is None:  # Respect nullable legacy data without silently funding it.
        raise ServiceError(409, "wallet_not_found", "The customer wallet is unavailable.")  # Roll back the complete operation.
    return row["wallet_balance_vnd"]  # Return exact PostgreSQL numeric money.

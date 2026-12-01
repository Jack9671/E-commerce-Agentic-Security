"""Maintain customer-owned address books with explicit default toggling."""  # Historical orders contain independent address snapshots.

from typing import Any  # Type dictionary fields and rows.
from psycopg import sql  # Quote fixed writable identifiers.
from psycopg.errors import UniqueViolation  # Translate default-address races.
from traditional_database.connection import connect_database  # Own complete transactions.
from traditional_services.authentication import Account  # Accept verified identity only.
from traditional_services.business import database_role, require_role  # Share portal checks.
from traditional_services.errors import ServiceError  # Expose safe conflicts.

FIELDS: set[str] = {"label", "is_default", "receiver_name", "phone", "province_name", "district_name", "ward_name", "street"}  # Match the address contract.


def list_addresses(account: Account) -> dict[str, Any]:  # Return only the signed-in customer's records.
    require_role(account, "customer")  # Reject seller access.
    with connect_database() as connection:  # Read the complete owned address book.
        rows: list[dict[str, Any]] = connection.execute("SELECT * FROM public.customer_address WHERE customer_id=%s ORDER BY is_default DESC,updated_at DESC,address_id DESC", (account.account_id,)).fetchall()  # Keep the default first.
    return {"addresses": rows}  # Preserve the documented envelope.


def save_address(account: Account, fields: dict[str, Any], address_id: int | None = None) -> dict[str, Any]:  # Create or replace a complete address.
    require_role(account, "customer")  # Enforce the customer portal.
    if not fields or not set(fields) <= FIELDS:  # Defend direct service callers too.
        raise ServiceError(422, "invalid_input", "Provide declared address fields only.")  # Never accept ownership changes.
    try:  # Roll back races before returning a public conflict.
        with connect_database() as connection:  # Keep ownership/default checks and the write together.
            database_role(connection, account.account_id, "customer")  # Hold current role stable through the address write.
            connection.execute("SELECT customer_id FROM public.customer WHERE customer_id=%s FOR UPDATE", (account.account_id,))  # Serialize address mutations for this customer.
            if address_id is not None and connection.execute("SELECT address_id FROM public.customer_address WHERE address_id=%s AND customer_id=%s", (address_id, account.account_id)).fetchone() is None:  # Hide unowned records before checking defaults.
                raise ServiceError(404, "address_not_found", "Address not found.")  # Do not disclose another customer's address.
            if fields.get("is_default") and connection.execute("SELECT 1 FROM public.customer_address WHERE customer_id=%s AND is_default AND address_id<>%s", (account.account_id, address_id or 0)).fetchone():  # Keep explicit toggle-off behavior.
                raise ServiceError(409, "default_address_exists", "Turn off the current default address first.")  # Do not silently replace another default.
            if address_id is None:  # Create a new saved address.
                columns: Any = sql.SQL(",").join(sql.Identifier(key) for key in fields)  # Quote validated columns.
                placeholders: Any = sql.SQL(",").join(sql.Placeholder() for _ in fields)  # Bind every value.
                row: Any = connection.execute(sql.SQL("INSERT INTO public.customer_address(customer_id,{}) VALUES (%s,{}) RETURNING *").format(columns, placeholders), [account.account_id, *fields.values()]).fetchone()  # Let PostgreSQL allocate the identifier.
            else:  # Replace only declared editable fields.
                setters: Any = sql.SQL(",").join(sql.SQL("{}=%s").format(sql.Identifier(key)) for key in fields)  # Exclude identity columns.
                row = connection.execute(sql.SQL("UPDATE public.customer_address SET {},updated_at=CURRENT_TIMESTAMP WHERE address_id=%s AND customer_id=%s RETURNING *").format(setters), [*fields.values(), address_id, account.account_id]).fetchone()  # Preserve historical orders.
    except UniqueViolation:  # Retain the database partial unique index as a final race guard.
        raise ServiceError(409, "default_address_exists", "Turn off the current default address first.") from None  # Sanitize constraint details.
    return row  # Return only after the transaction commits.


def delete_address(account: Account, address_id: int) -> None:  # Remove one owned record without selecting another default.
    require_role(account, "customer")  # Enforce role before borrowing a connection.
    with connect_database() as connection:  # Serialize with default toggles and edits.
        database_role(connection, account.account_id, "customer")  # Verify current role through deletion.
        connection.execute("SELECT customer_id FROM public.customer WHERE customer_id=%s FOR UPDATE", (account.account_id,))  # Match the address-write lock order.
        row: Any = connection.execute("DELETE FROM public.customer_address WHERE address_id=%s AND customer_id=%s RETURNING address_id", (address_id, account.account_id)).fetchone()  # Scope the delete to its owner.
        if row is None:  # Hide missing and unowned records equally.
            raise ServiceError(404, "address_not_found", "Address not found.")  # Leave other addresses untouched.

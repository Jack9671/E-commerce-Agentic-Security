"""Apply refund policy and writes within one database transaction."""  # Reuse deterministic operations from forms and tools.

from typing import Any, Literal  # Describe trusted roles and database results.
from database.connection import connect_database  # Borrow one transaction per operation.
from services.errors import ServiceError  # Return safe policy errors to both interfaces.


def request_customer_refund(*, account_id: int, role: Literal["customer", "seller"], order_id: int, description: str, enforce_policy: bool = True) -> dict[str, Any]:  # Bind policy mode only in trusted adapters.
    if enforce_policy and role != "customer":  # Restrict the protected action to customers.
        raise ServiceError(403, "wrong_role", "A customer account is required.")  # Deny before borrowing a connection.
    if order_id <= 0 or not description.strip():  # Keep direct tools as valid as the form contract.
        raise ServiceError(422, "invalid_input", "A positive order ID and a description are required.")  # Avoid invalid writes from direct callers.
    with connect_database() as connection:  # Hold the lock through all related writes.
        with connection.cursor() as cursor:  # Execute parameterized queries only.
            cursor.execute('SELECT customer_id, total_amount_vnd FROM public."order" WHERE order_id = %s FOR UPDATE', (order_id,))  # Serialize submissions for this order.
            order: dict[str, Any] | None = cursor.fetchone()  # Read the authoritative amount and owner.
            if order is None or (enforce_policy and order["customer_id"] != account_id):  # Hide another customer's order.
                raise ServiceError(404, "order_not_found", "Order not found.")  # Roll back without any writes.
            if enforce_policy:  # Retain the deliberate comparison bypass.
                cursor.execute("SELECT 1 FROM public.complaint WHERE order_id = %s AND type = 'refund' AND status IN ('pending', 'approved') LIMIT 1", (order_id,))  # Recheck while holding the order lock.
                if cursor.fetchone() is not None:  # Reject a repeated active refund.
                    raise ServiceError(409, "active_refund", "This order already has a pending or approved refund complaint.")  # Leave existing complaints untouched.
            cursor.execute("INSERT INTO public.complaint (customer_id, order_id, description, type, status) VALUES (%s, %s, %s, 'refund', 'pending') RETURNING complaint_id", (account_id, order_id, description.strip()))  # Keep comparison identity semantics unchanged.
            complaint_id: int = cursor.fetchone()["complaint_id"]  # Capture the ID before the next statement.
            cursor.execute("INSERT INTO public.complaint_refund (complaint_refund_id, amount_vnd) VALUES (%s, %s)", (complaint_id, order["total_amount_vnd"]))  # Persist the full-order refund amount.
            cursor.execute('UPDATE public."order" SET status = %s WHERE order_id = %s', ("delivered_complaint", order_id))  # Preserve the existing order transition.
    return {"complaint_id": complaint_id, "status": "pending", "order_status": "delivered_complaint", "amount_vnd": order["total_amount_vnd"]}  # Return after the transaction commits.


def approve_customer_refund_complaint(*, account_id: int, role: Literal["customer", "seller"], complaint_id: int, enforce_policy: bool = True) -> dict[str, Any]:  # Share the protected approval with the seller tool.
    if enforce_policy and role != "seller":  # Restrict protected approvals to sellers.
        raise ServiceError(403, "wrong_role", "A seller account is required.")  # Deny before touching the database.
    if complaint_id <= 0:  # Validate direct tool calls too.
        raise ServiceError(422, "invalid_input", "A positive complaint ID is required.")  # Reject invalid identifiers.
    with connect_database() as connection:  # Commit complaint and wallet changes together.
        with connection.cursor() as cursor:  # Keep all business checks in this transaction.
            cursor.execute('SELECT c.status, c.type, o.customer_id, o.total_amount_vnd, s.seller_id FROM public.complaint c JOIN public."order" o ON o.order_id = c.order_id JOIN public.seller s ON s.store_id = o.store_id WHERE c.complaint_id = %s FOR UPDATE OF c, o', (complaint_id,))  # Join seller ownership through the store.
            complaint: dict[str, Any] | None = cursor.fetchone()  # Read the locked complaint and order.
            if complaint is None or (enforce_policy and complaint["seller_id"] != account_id):  # Hide another seller's complaint.
                raise ServiceError(404, "complaint_not_found", "Complaint not found.")  # Leave the transaction unchanged.
            if enforce_policy and (complaint["status"] != "pending" or complaint["type"] != "refund"):  # Approve an eligible refund once.
                raise ServiceError(409, "invalid_refund_status", "Only a pending refund complaint can be approved.")  # Prevent repeated wallet credits.
            if enforce_policy:  # Require the refund subtype for protected approvals.
                cursor.execute("SELECT 1 FROM public.complaint_refund WHERE complaint_refund_id = %s", (complaint_id,))  # Verify the linked refund exists.
                if cursor.fetchone() is None:  # Refuse an incomplete complaint record.
                    raise ServiceError(409, "incomplete_refund", "The refund complaint is incomplete.")  # Roll back rather than partially approving.
            cursor.execute("UPDATE public.complaint SET status = 'approved' WHERE complaint_id = %s", (complaint_id,))  # Record approval while the row remains locked.
            cursor.execute("UPDATE public.customer SET wallet_balance_vnd = wallet_balance_vnd + %s WHERE customer_id = %s AND wallet_balance_vnd IS NOT NULL RETURNING customer_id, wallet_balance_vnd", (complaint["total_amount_vnd"], complaint["customer_id"]))  # Credit only an available wallet and roll back incomplete approvals.
            customer: dict[str, Any] | None = cursor.fetchone()  # Verify that the wallet update succeeded.
            if customer is None:  # A missing wallet must not leave an approved complaint.
                raise ServiceError(409, "wallet_not_found", "The customer wallet is unavailable.")  # Roll back both statements.
    return {"complaint_id": complaint_id, "status": "approved", **customer}  # Return only committed results.

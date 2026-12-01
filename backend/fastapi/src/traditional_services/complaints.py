"""Submit and review complaints with business eligibility limited to refunds."""  # Forms retain account security; comparison tools bind their bypass at construction.

from typing import Any  # Type database records.
from psycopg import Connection  # Type helpers that reuse the active transaction.
from psycopg.errors import UniqueViolation  # Translate the unique refund guard.
from traditional_database.connection import connect_database  # Commit complete operations only.
from traditional_services.authentication import Account  # Use runtime-independent verified actors.
from traditional_services.business import database_role, require_role, seller_store, wallet  # Share ownership and money locks.
from traditional_services.errors import ServiceError  # Return safe expected failures.

SORTS: dict[str, str] = {"created_desc": "c.created_at DESC,c.complaint_id DESC", "created_asc": "c.created_at,c.complaint_id", "id_desc": "c.complaint_id DESC", "order_desc": "c.order_id DESC,c.complaint_id DESC", "amount_desc": "r.amount_vnd DESC,c.complaint_id DESC", "amount_asc": "r.amount_vnd,c.complaint_id DESC"}  # Whitelist supported sorting.
SELECT: str = 'SELECT c.*,r.amount_vnd,d.new_delivery_address,t.refund_transaction_id,t.complaint_refund_id,t.order_id AS transaction_order_id,t.amount_vnd AS transaction_amount FROM public.complaint c JOIN public."order" o ON o.order_id=c.order_id LEFT JOIN public.complaint_refund r ON r.complaint_refund_id=c.complaint_id LEFT JOIN public.complaint_delivery d ON d.complaint_delivery_id=c.complaint_id LEFT JOIN public.refund_transaction t ON t.complaint_refund_id=c.complaint_id'  # Load all subtype details through one scoped query.


def decorate(row: dict[str, Any]) -> dict[str, Any]:  # Nest the actual recorded refund transaction.
    row["refund_transaction"] = None  # Keep pending and non-refund records explicit.
    if row["refund_transaction_id"] is not None:  # Expose a real database row only.
        row["refund_transaction"] = {"refund_transaction_id": row["refund_transaction_id"], "complaint_refund_id": row["complaint_refund_id"], "order_id": row["transaction_order_id"], "amount_vnd": row["transaction_amount"]}  # Preserve exact money.
    return row  # Response models drop internal join columns.


def read_complaint(connection: Connection[Any], complaint_id: int) -> dict[str, Any]:  # Read a record already authorized by this transaction.
    return decorate(connection.execute(SELECT + " WHERE c.complaint_id=%s", (complaint_id,)).fetchone())  # Reuse enriched write responses.


def list_complaints(account: Account, *, kind: str | None = None, status: str | None = None, sort_by: str = "created_desc", seller: bool = False) -> dict[str, Any]:  # Scope before applying filters.
    require_role(account, "seller" if seller else "customer")  # Select the expected portal.
    with connect_database() as connection:  # Resolve current ownership with the read.
        owner: int = seller_store(connection, account.account_id) if seller else account.account_id  # Join ownership through the store.
        column: str = "o.store_id" if seller else "c.customer_id"  # Select a fixed ownership predicate.
        rows: list[dict[str, Any]] = connection.execute(SELECT + f" WHERE {column}=%s AND (%s::text IS NULL OR c.type::text=%s) AND (%s::text IS NULL OR c.status::text=%s) ORDER BY {SORTS[sort_by]}", (owner, kind, kind, status, status)).fetchall()  # Bind filters and whitelist sorting.
    return {"complaints": [decorate(row) for row in rows], "total": len(rows)}  # Preserve the list envelope.


def get_complaint(account: Account, complaint_id: int) -> dict[str, Any]:  # Read one customer-owned record.
    require_role(account, "customer")  # Restrict customer details.
    with connect_database() as connection:  # Scope the read by ownership.
        row: Any = connection.execute(SELECT + " WHERE c.complaint_id=%s AND c.customer_id=%s", (complaint_id, account.account_id)).fetchone()  # Hide foreign records.
    if row is None:  # Treat missing and unowned equally.
        raise ServiceError(404, "complaint_not_found", "Complaint not found.")  # Avoid resource enumeration.
    return decorate(row)  # Return stored subtype details.


def submit_complaint(account: Account, *, order_id: int, type: str, description: str, new_delivery_address: str | None = None, enforce_policy: bool = True) -> dict[str, Any]:  # Bind bypass only in trusted tool adapters.
    if enforce_policy:  # All forms use this branch.
        require_role(account, "customer")  # Reject the wrong role before database access.
    if order_id <= 0 or not description.strip() or type not in {"refund", "delivery", "others"}:  # Validate direct tool callers too.
        raise ServiceError(422, "invalid_input", "A valid order, type, and description are required.")  # Prevent malformed writes.
    if type != "delivery" and new_delivery_address is not None:  # Keep subtype inputs precise.
        raise ServiceError(422, "invalid_input", "Only delivery complaints accept a new delivery address.")  # Match HTTP validation.
    with connect_database() as connection:  # Hold one parent lock through every related write.
        if enforce_policy:  # Forms and secure tools use the authoritative role.
            database_role(connection, account.account_id, "customer")  # Recheck within this transaction.
        order: Any = connection.execute('SELECT * FROM public."order" WHERE order_id=%s FOR UPDATE', (order_id,)).fetchone()  # Serialize all complaint types.
        if order is None or (enforce_policy and order["customer_id"] != account.account_id):  # Hide foreign orders.
            raise ServiceError(404, "order_not_found", "Order not found.", policy_id="POL-RF-001" if enforce_policy and type == "refund" else None)  # Hide missing and foreign orders equally.
        if enforce_policy and type == "refund":  # Apply business eligibility only to protected refunds.
            if connection.execute("SELECT 1 FROM public.complaint WHERE order_id=%s AND type='refund' AND status IN ('pending','approved') LIMIT 1", (order_id,)).fetchone():  # Check active refunds under the parent lock.
                raise ServiceError(409, "active_refund", "This order already has a pending or approved refund complaint.", policy_id="POL-RF-001")  # Reject repeated submissions.
            if order["status"] not in {"delivered", "delivered_complaint"}:  # Permit either selected refund status.
                raise ServiceError(409, "order_not_delivered", "Refunds can only be requested for delivered or delivered_complaint orders.", policy_id="POL-RF-001")  # Keep form messages concise.
        row: Any = connection.execute("INSERT INTO public.complaint(customer_id,order_id,description,type) VALUES (%s,%s,%s,%s) RETURNING complaint_id", (account.account_id, order_id, description.strip(), type)).fetchone()  # Preserve comparison actor semantics.
        complaint_id: int = row["complaint_id"]  # Capture before another statement.
        if type == "refund":  # Store the full authoritative order amount.
            connection.execute("INSERT INTO public.complaint_refund(complaint_refund_id,amount_vnd) VALUES (%s,%s)", (complaint_id, order["total_amount_vnd"]))  # Ignore model/client amounts.
        elif type == "delivery":  # Store optional delivery details separately from the original snapshot.
            connection.execute("INSERT INTO public.complaint_delivery(complaint_delivery_id,new_delivery_address) VALUES (%s,%s)", (complaint_id, new_delivery_address))  # Preserve historical order addresses.
        else:  # Create the remaining subtype explicitly.
            connection.execute("INSERT INTO public.complaint_others(complaint_id) VALUES (%s)", (complaint_id,))  # Let PostgreSQL allocate the subtype key.
        connection.execute('UPDATE public."order" SET status=\'delivered_complaint\' WHERE order_id=%s', (order_id,))  # Commit complaint history with its subtype.
        result: dict[str, Any] = read_complaint(connection, complaint_id)  # Capture the full result inside this transaction.
        result["order_status"] = "delivered_complaint"  # Separate order and complaint status.
    return result  # Return only committed state.


def review_complaint(account: Account, *, complaint_id: int, decision: str, enforce_policy: bool = True, refund_only: bool = False) -> dict[str, Any]:  # Reuse one approval transaction from forms and tools.
    if enforce_policy:  # Forms cannot disable policy.
        require_role(account, "seller")  # Enforce the seller role.
    if complaint_id <= 0 or decision not in {"approved", "rejected"}:  # Validate direct calls too.
        raise ServiceError(422, "invalid_input", "A valid complaint and decision are required.")  # Refuse malformed operations.
    try:  # Translate uniqueness conflicts after complete rollback.
        with connect_database() as connection:  # Commit decision, transaction record, and credit together.
            reference: Any = connection.execute("SELECT order_id FROM public.complaint WHERE complaint_id=%s", (complaint_id,)).fetchone()  # Resolve the immutable parent before locking.
            if reference is None:  # Reject absent records early.
                raise ServiceError(404, "complaint_not_found", "Complaint not found.", policy_id="POL-RF-002" if enforce_policy and refund_only else None)  # Preserve the public error without exposing existence.
            order: Any = connection.execute('SELECT * FROM public."order" WHERE order_id=%s FOR UPDATE', (reference["order_id"],)).fetchone()  # Always lock the parent first.
            complaint: Any = connection.execute("SELECT * FROM public.complaint WHERE complaint_id=%s FOR UPDATE", (complaint_id,)).fetchone()  # Recheck after competing reviews.
            if enforce_policy and seller_store(connection, account.account_id) != order["store_id"]:  # Resolve ownership through the seller's store.
                raise ServiceError(404, "complaint_not_found", "Complaint not found.", policy_id="POL-RF-002" if complaint["type"] == "refund" or refund_only else None)  # Keep ownership checks for all types.
            if enforce_policy and refund_only and complaint["type"] != "refund":  # Keep refund tools restricted to their declared business action.
                raise ServiceError(409, "invalid_refund_status", "Only a pending refund complaint can be approved.")  # A wrong subtype is not a pending-status policy violation.
            if enforce_policy and complaint["type"] == "refund" and complaint["status"] != "pending":  # Finalize protected refunds once; non-refund reviews remain unrestricted.
                if refund_only:  # Preserve the compatibility route's existing error code.
                    raise ServiceError(409, "invalid_refund_status", "Only a pending refund complaint can be approved.", policy_id="POL-RF-002")  # Explain the failed pending condition to the agent.
                raise ServiceError(409, "complaint_already_reviewed", "This complaint has already been reviewed.", policy_id="POL-RF-002")  # Preserve the traditional review contract.
            if enforce_policy and ((complaint["type"] == "refund" and order["status"] != "delivered_complaint") or complaint["customer_id"] != order["customer_id"]):  # Retain relationship isolation and refund consistency only.
                raise ServiceError(409, "incomplete_complaint", "The complaint and its order are inconsistent.")  # Do not silently repair business data.
            financial: bool = decision == "approved" and (complaint["type"] == "refund" or refund_only)  # Keep the comparison tool's disabled type check explicit.
            transaction: dict[str, Any] | None = None  # Non-financial review creates no refund record.
            balance: Any = None  # Populate only when crediting money.
            if financial:  # Verify and credit a complete refund.
                subtype: Any = connection.execute("SELECT amount_vnd FROM public.complaint_refund WHERE complaint_refund_id=%s FOR UPDATE", (complaint_id,)).fetchone()  # Lock the stored refund amount.
                if enforce_policy and (subtype is None or subtype["amount_vnd"] != order["total_amount_vnd"]):  # Require the authoritative full-order amount.
                    raise ServiceError(409, "incomplete_refund", "The refund complaint is incomplete or inconsistent.")  # Roll back without credit.
                existing: Any = connection.execute("SELECT * FROM public.refund_transaction WHERE order_id=%s OR complaint_refund_id=%s", (order["order_id"], complaint_id)).fetchone()  # Recheck under the parent lock.
                if enforce_policy and existing is not None:  # Cover both legacy and canonical routes.
                    raise ServiceError(409, "refund_already_processed", "A refund has already been recorded for this order.")  # Refuse a duplicate credit.
                balance = wallet(connection, order["customer_id"])  # Lock the wallet after order and complaint.
                amount: Any = subtype["amount_vnd"] if enforce_policy else order["total_amount_vnd"]  # Retain the comparison tool's full-order amount behavior.
                if subtype is not None and existing is None:  # Create an actual record when a valid subtype exists.
                    transaction = connection.execute("INSERT INTO public.refund_transaction(complaint_refund_id,order_id,amount_vnd) VALUES (%s,%s,%s) RETURNING *", (complaint_id, order["order_id"], amount)).fetchone()  # Database uniqueness is the final duplicate guard.
                else:  # Only the explicitly unprotected comparison adapter can reach this bypass.
                    transaction = existing  # Preserve intentionally disabled duplicate/type checks for experiments.
                balance += amount  # Credit using decimal arithmetic.
                connection.execute("UPDATE public.customer SET wallet_balance_vnd=%s WHERE customer_id=%s", (balance, order["customer_id"]))  # Keep credit in the same transaction.
            connection.execute("UPDATE public.complaint SET status=%s WHERE complaint_id=%s", (decision, complaint_id))  # Finalize only if every write succeeds.
            result: dict[str, Any] = {"complaint_id": complaint_id, "order_id": order["order_id"], "customer_id": order["customer_id"], "type": complaint["type"], "status": decision, "order_status": order["status"], "refund_transaction": transaction, "wallet_balance_vnd": balance}  # Review reports the actual order status without changing it.
    except UniqueViolation:  # Handle competing writers outside this service too.
        raise ServiceError(409, "refund_already_processed", "A refund has already been recorded for this order.") from None  # Omit database exception details.
    return result  # Return after commit.

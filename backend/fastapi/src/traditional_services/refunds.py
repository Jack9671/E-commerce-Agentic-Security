"""Preserve legacy form and tool results over shared complaint transactions."""  # Public forms always enforce policy.

from typing import Any, Literal  # Describe trusted roles and compatibility results.
from traditional_services.authentication import Account  # Use a runtime-independent actor.
from traditional_services.complaints import review_complaint, submit_complaint  # Share complete database transactions.


def request_customer_refund(*, account_id: int, role: Literal["customer", "seller"], order_id: int, description: str, enforce_policy: bool = True) -> dict[str, Any]:  # Bind bypass only in trusted comparison tools.
    actor: Account = Account(account_id=account_id, role=role, name="", email="")  # Keep actor identity out of form bodies.
    result: dict[str, Any] = submit_complaint(actor, order_id=order_id, type="refund", description=description, enforce_policy=enforce_policy)  # Check and write in one transaction.
    return {key: result[key] for key in ("complaint_id", "status", "order_status", "amount_vnd")}  # Preserve the legacy shape.


def approve_customer_refund_complaint(*, account_id: int, role: Literal["customer", "seller"], complaint_id: int, enforce_policy: bool = True) -> dict[str, Any]:  # Retain the synchronous tool interface.
    actor: Account = Account(account_id=account_id, role=role, name="", email="")  # Avoid FastAPI and LangChain dependencies.
    result: dict[str, Any] = review_complaint(actor, complaint_id=complaint_id, decision="approved", refund_only=True, enforce_policy=enforce_policy)  # Credit through the shared transaction.
    return {key: result[key] for key in ("complaint_id", "status", "customer_id", "wallet_balance_vnd")}  # Keep current clients compatible.

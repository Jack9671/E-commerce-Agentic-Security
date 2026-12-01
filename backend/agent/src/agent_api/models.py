"""Agent-owned review argument contracts."""  # Do not depend on traditional request models.
from decimal import Decimal  # Preserve exact money.
from typing import Literal  # Type fixed statuses.
from pydantic import BaseModel, ConfigDict, Field  # Reject unknown arguments.


class RequestModel(BaseModel):  # Reject unknown public request fields.
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)  # Reject identity, amount, and policy overrides.


class RefundRequest(RequestModel):  # Submit a refund for the authenticated customer.
    order_id: int = Field(gt=0, strict=True)  # Reject booleans and nonpositive identifiers.
    description: str = Field(min_length=1, max_length=10000)  # Reject blank descriptions after trimming.


class ApprovalRequest(RequestModel):  # Approve a complaint as the authenticated seller.
    complaint_id: int = Field(gt=0, strict=True)  # Require a positive integer identifier.


class RefundResponse(BaseModel):  # Distinguish complaint and order statuses.
    complaint_id: int  # Identify the new complaint.
    status: Literal["pending"]  # Report complaint state.
    order_status: Literal["delivered_complaint"]  # Report the order transition.
    amount_vnd: Decimal  # Serialize money as an exact decimal string.


class ApprovalResponse(BaseModel):  # Return the committed wallet update.
    complaint_id: int  # Identify the approved complaint.
    status: Literal["approved"]  # Report its approved state.
    customer_id: int  # Identify the credited customer.
    wallet_balance_vnd: Decimal  # Serialize the balance as a decimal string.

"""Validate form requests without accepting identity or policy overrides."""  # Declare explicit HTTP contracts.

from decimal import Decimal  # Preserve PostgreSQL monetary precision.
from typing import Literal, Self  # Type fixed statuses and validated models.
from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, model_validator  # Validate fields and hide password representations.
from services.authentication import Account  # Reuse public account details.


class RequestModel(BaseModel):  # Reject unknown public request fields.
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)  # Reject identity, amount, and policy overrides.


class SignupRequest(RequestModel):  # Register a customer or a seller with a new store.
    name: str = Field(min_length=1, max_length=200)  # Require a bounded display name.
    email: EmailStr  # Validate the email structure.
    password: SecretStr = Field(min_length=8, max_length=128)  # Hide credentials in representations.
    role: Literal["customer", "seller"]  # Limit account types.
    store_name: str | None = Field(default=None, min_length=1, max_length=200)  # Require this for sellers only.
    store_address: str | None = Field(default=None, max_length=1000)  # Accept an optional store address.

    @model_validator(mode="after")  # Enforce role-specific store fields.
    def validate_store(self) -> Self:  # Return the validated signup request.
        if self.role == "seller" and self.store_name is None:  # Require a new store name.
            raise ValueError("Seller registration requires store_name.")  # Prevent incomplete seller registration.
        if self.role == "customer" and (self.store_name is not None or self.store_address is not None):  # Keep customer fields precise.
            raise ValueError("Customer registration does not accept store details.")  # Reject misleading fields.
        return self  # Continue with the validated role.


class LoginRequest(RequestModel):  # Accept only login credentials.
    email: EmailStr  # Validate email structure.
    password: SecretStr = Field(min_length=1, max_length=128)  # Permit existing password lengths.


class LoginResponse(BaseModel):  # Document the signed token response.
    access_token: str  # Return the short-lived credential.
    token_type: Literal["bearer"]  # Identify the authorization scheme.
    expires_in: int  # Report the lifetime in seconds.
    account: Account  # Exclude password hashes.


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

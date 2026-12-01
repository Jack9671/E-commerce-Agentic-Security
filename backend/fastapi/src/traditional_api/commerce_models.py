"""Typed request and response contracts for traditional storefront interaction."""  # Reject identity overrides at the HTTP boundary.

from datetime import datetime  # Describe database timestamps.
from decimal import Decimal  # Preserve exact monetary inputs and outputs.
from typing import Any, Literal, Self  # Type enums and shared serializers.
from pydantic import BaseModel, EmailStr, Field, SecretStr, field_serializer, field_validator, model_validator  # Validate declared fields only.
from traditional_api.models import RequestModel  # Reuse strict request-field handling.

OrderStatus = Literal["pending", "paid", "shipped", "delivered", "delivered_complaint", "canceled"]  # Match the database enum.
ComplaintType = Literal["refund", "delivery", "others"]  # Match complaint subtypes.
ProcessStatus = Literal["pending", "approved", "rejected", "error"]  # Exclude obsolete statuses.
Gender = Literal["women", "men"]  # Describe derived catalog filters.
Category = Literal["tee", "shirt", "polo", "skirt", "short", "tote"]  # Describe the canonical prefixes.


class ResponseModel(BaseModel):  # Give all money one wire representation.
    @field_serializer("*", check_fields=False)  # Apply to inherited response fields.
    def serialize_value(self, value: Any) -> Any:  # Let nested models retain their own serializers.
        return format(value, ".2f") if isinstance(value, Decimal) else value  # Serialize numeric money as a fixed decimal string.


class AccountProfile(ResponseModel):  # Expose complete role-specific account details.
    account_id: int  # Identify the authenticated account.
    name: str  # Display the account name.
    email: str  # Return normalized email.
    role: Literal["customer", "seller"]  # Identify the database role.
    customer_id: int | None = None  # Equal account_id for customers.
    wallet_balance_vnd: Decimal | None = None  # Expose only the current customer's balance.
    seller_id: int | None = None  # Equal account_id for sellers.
    store_id: int | None = None  # Identify the seller's bound store.
    store_name: str | None = None  # Display its real database name.


class TokenResponse(ResponseModel):  # Support both registration and login.
    access_token: str  # Authorize later requests.
    token_type: Literal["bearer"]  # Describe the authorization header.
    expires_in: int  # Express token lifetime in seconds.
    account: AccountProfile  # Never return password hashes.


class CustomerRegistration(RequestModel):  # Bind the role through the endpoint path.
    name: str = Field(min_length=1, max_length=100)  # Require a trimmed display name.
    email: EmailStr  # Validate email structure.
    password: SecretStr = Field(min_length=8, max_length=128)  # Hide password representations.


class SellerRegistration(CustomerRegistration):  # Create one new store per seller.
    store_name: str = Field(min_length=1, max_length=150)  # Require a public store name.
    store_address: str | None = Field(default=None, max_length=500)  # Accept optional store metadata.
    seller_notes: str | None = Field(default=None, max_length=1000)  # Keep internal notes private to seller routes.


class StoreResponse(ResponseModel):  # Describe a public store directory entry.
    store_id: int  # Identify the store.
    name: str  # Show the actual store name.
    address: str | None  # Accept an unset address.
    item_count: int  # Count catalog records.


class StoresResponse(ResponseModel):  # Wrap the public directory.
    stores: list[StoreResponse]  # Return matching stores.
    total: int  # Count all matches.


class SellerStoreResponse(ResponseModel):  # Expose private metadata only to the owning seller.
    store_id: int  # Identify the bound store.
    seller_id: int  # Identify the authenticated seller.
    name: str  # Display the store name.
    address: str | None  # Accept an unset address.
    seller_notes: str | None  # Return the seller's private notes.


class ItemResponse(ResponseModel):  # Describe real catalog data and derived presentation fields.
    item_id: int  # Identify the item.
    store_id: int  # Identify its owning store.
    name: str  # Preserve the stored name.
    current_price_vnd: Decimal  # Serialize exact unit price.
    stock_quantity: int  # Report current available stock.
    image_url: str | None  # Preserve the stored URL or path.
    gender: Gender | None  # Derive from the name prefix.
    cat: Category | None  # Derive from the same prefix.


class PublicItemResponse(ItemResponse):  # Add the storefront's store badge.
    store_name: str  # Avoid frontend store-name inference.


class ItemsResponse(ResponseModel):  # Wrap paginated storefront items.
    items: list[PublicItemResponse]  # Return only the selected page.
    page: int  # Echo the current page.
    page_size: int  # Echo the requested page size.
    total: int  # Count matching items across all pages.
    total_pages: int  # Report page count.


class SellerItemsResponse(ResponseModel):  # Keep seller inventory independent of customer data.
    items: list[ItemResponse]  # Return only owned items.
    total: int  # Count results.


class ItemFields(RequestModel):  # Validate common item constraints.
    @field_validator("*", check_fields=False)  # Validate image input without changing existing URLs.
    @classmethod  # Run independently of an instance.
    def validate_image(cls, value: Any, info: Any) -> Any:  # Restrict images to supported public locations.
        if info.field_name == "image_url" and value is not None and not (value.startswith(("https://", "http://", "/images/")) and not value.startswith("//")):  # Disallow executable and protocol-relative URLs.
            raise ValueError("Use an HTTP/HTTPS URL or an /images/ path.")  # Return a standard validation error.
        return value  # Preserve null or the original location.


class CreateItem(ItemFields):  # Accept only writable database columns.
    name: str = Field(min_length=1, max_length=200)  # Permit unknown category prefixes.
    current_price_vnd: Decimal = Field(ge=0, decimal_places=2, allow_inf_nan=False)  # Accept exact nonnegative prices.
    stock_quantity: int = Field(ge=0, strict=True)  # Reject booleans and fractional stock.
    image_url: str | None = Field(default=None, max_length=2000)  # Store an optional public image.


class UpdateItem(ItemFields):  # Distinguish omitted fields from explicit null image removal.
    name: str | None = Field(default=None, min_length=1, max_length=200)  # Keep omitted names unchanged.
    current_price_vnd: Decimal | None = Field(default=None, ge=0, decimal_places=2, allow_inf_nan=False)  # Preserve historical order prices.
    stock_quantity: int | None = Field(default=None, ge=0, strict=True)  # Update available stock.
    image_url: str | None = Field(default=None, max_length=2000)  # Permit clearing an image.

    @model_validator(mode="after")  # Reject empty updates and null required columns.
    def require_update(self) -> Self:  # Preserve PATCH semantics.
        if not self.model_fields_set or any(getattr(self, key) is None for key in self.model_fields_set - {"image_url"}):  # Only image_url can explicitly become null.
            raise ValueError("Provide at least one non-null writable field; image_url may be null.")  # Avoid invalid database writes.
        return self  # Use model_dump(exclude_unset=True) in the route.


class AddressFields(RequestModel):  # Support saved addresses and the existing optional district column.
    label: Literal["Home", "Work", "Other"]  # Match the database constraint.
    is_default: bool = Field(default=False, strict=True)  # Do not coerce strings into flags.
    receiver_name: str = Field(min_length=1, max_length=100)  # Require a bounded receiver name.
    phone: str = Field(pattern=r"^[0-9]{10}$")  # Require exactly ten ASCII digits.
    province_name: str = Field(min_length=1, max_length=100)  # Store a readable province name.
    district_name: str | None = Field(default=None, max_length=100)  # Preserve nullable district data.
    ward_name: str = Field(min_length=1, max_length=100)  # Store a readable ward name.
    street: str = Field(min_length=1)  # Require a nonblank street.


class AddressResponse(ResponseModel):  # Return the complete saved record.
    address_id: int  # Identify the saved address.
    customer_id: int  # Identify its owner.
    label: Literal["Home", "Work", "Other"]  # Preserve the stored label.
    is_default: bool  # Report the saved default flag.
    receiver_name: str  # Return the receiver name.
    phone: str  # Return its validated phone number.
    province_name: str  # Return the province.
    district_name: str | None  # Preserve an optional district.
    ward_name: str  # Return the ward.
    street: str  # Return the street.
    updated_at: datetime  # Serialize the database timestamp.


class AddressesResponse(ResponseModel):  # Wrap the owned address book.
    addresses: list[AddressResponse]  # Sort the default first.


class DefaultAddress(RequestModel):  # Explicitly set or unset one default.
    is_default: bool = Field(strict=True)  # Reject undeclared ownership fields.


class DefaultAddressResponse(ResponseModel):  # Confirm the changed flag.
    address_id: int  # Identify the changed address.
    is_default: bool  # Return its committed state.
    updated_at: datetime  # Report the update timestamp.


class OrderLineRequest(RequestModel):  # Let the server resolve prices and store ownership.
    item_id: int = Field(gt=0, strict=True)  # Require a real item identifier.
    quantity: int = Field(gt=0, strict=True)  # Require a positive whole quantity.


class CreateOrder(RequestModel):  # Preserve the contract's shipping snapshot.
    receiver_name: str = Field(min_length=1, max_length=100)  # Match the order column.
    receiver_phone: str = Field(pattern=r"^[0-9]{10}$")  # Match the database phone constraint.
    delivery_address: str = Field(min_length=1)  # Keep historical address snapshots independent of the address book.
    items: list[OrderLineRequest] = Field(min_length=1, max_length=50)  # Bound work per submission.

    @model_validator(mode="after")  # Reject duplicate identifiers before stock mutation.
    def unique_items(self) -> Self:  # Keep the order-item primary key valid.
        if len({item.item_id for item in self.items}) != len(self.items):  # Require one quantity per item.
            raise ValueError("Duplicate item_id values are not allowed.")  # Return HTTP 422.
        return self  # Continue with validated lines.


class OrderLineResponse(ResponseModel):  # Return authoritative price snapshots.
    item_id: int  # Identify the ordered item.
    name: str  # Display the current item name.
    quantity: int  # Report the reserved quantity.
    snapshot_price_vnd: Decimal  # Preserve the price paid for this order.
    image_url: str | None  # Display its available image.


class OrderResponse(ResponseModel):  # Share order details across list and detail endpoints.
    order_id: int  # Identify the order.
    customer_id: int  # Identify its owning customer.
    store_id: int  # Identify its single store.
    store_name: str  # Display the real store name.
    receiver_name: str  # Return the receiver snapshot.
    receiver_phone: str  # Return the phone snapshot.
    delivery_address: str  # Return the address snapshot.
    status: OrderStatus  # Report the current lifecycle stage.
    shipping_fee_vnd: Decimal  # Report the fixed fee used by this application.
    total_amount_vnd: Decimal  # Report the authoritative total.
    created_at: datetime  # Preserve the creation timestamp.
    delivered_at: datetime | None  # Remain null before delivery.
    items: list[OrderLineResponse]  # Return ordered lines.


class OrdersResponse(ResponseModel):  # Wrap role-scoped order records.
    orders: list[OrderResponse]  # Never include another account's records.
    total: int  # Count returned orders.


class PaymentResponse(ResponseModel):  # Confirm the atomic debit.
    order_id: int  # Identify the paid order.
    status: Literal["paid"]  # Confirm the committed transition.
    total_amount_vnd: Decimal  # Report the debited amount.
    wallet_balance_vnd: Decimal  # Report the remaining balance.


class CancellationResponse(ResponseModel):  # Confirm restored inventory and any payment return.
    order_id: int  # Identify the canceled order.
    status: Literal["canceled"]  # Confirm the committed transition.
    wallet_balance_vnd: Decimal  # Report the resulting customer balance.


class SellerOrderStatus(RequestModel):  # Sellers fulfill orders after customer payment.
    status: Literal["shipped", "delivered"]  # Never debit a customer wallet through seller actions.


class SellerOrderResponse(ResponseModel):  # Confirm one sequential fulfillment transition.
    order_id: int  # Identify the updated order.
    store_id: int  # Identify its owning store.
    status: Literal["shipped", "delivered"]  # Report the next stage.
    delivered_at: datetime | None  # Set only on delivery.


class CreateComplaint(RequestModel):  # Accept all three deterministic complaint forms.
    order_id: int = Field(gt=0, strict=True)  # Require an owned order; only refunds have status eligibility.
    type: ComplaintType  # Select the matching subtype.
    description: str = Field(min_length=1, max_length=10000)  # Require a trimmed description.
    new_delivery_address: str | None = Field(default=None, max_length=500)  # Store optional delivery details.

    @model_validator(mode="after")  # Keep delivery-only input precise.
    def delivery_only(self) -> Self:  # Permit null for other complaint types.
        if self.type != "delivery" and self.new_delivery_address is not None:  # Reject unrelated payloads.
            raise ValueError("new_delivery_address is only valid for delivery complaints.")  # Prevent subtype confusion.
        return self  # Continue with the declared subtype.


class RefundTransaction(ResponseModel):  # Describe the unique recorded wallet refund.
    refund_transaction_id: int  # Identify the transaction.
    complaint_refund_id: int  # Link the complaint subtype.
    order_id: int  # Prevent another refund for the same order.
    amount_vnd: Decimal  # Record the credited full-order amount.


class ComplaintResponse(ResponseModel):  # Share enriched complaint details.
    complaint_id: int  # Identify the complaint.
    customer_id: int  # Identify the submitter.
    order_id: int  # Link the order.
    type: ComplaintType  # Identify its subtype.
    description: str  # Return the trimmed description.
    status: ProcessStatus  # Report the review state.
    amount_vnd: Decimal | None  # Populate for refunds only.
    new_delivery_address: str | None  # Populate for delivery complaints when supplied.
    refund_transaction: RefundTransaction | None  # Remain null before approval.
    created_at: datetime  # Preserve creation time.


class CreatedComplaintResponse(ComplaintResponse):  # Include the order transition on creation.
    order_status: Literal["delivered_complaint"]  # Preserve complaint history.


class ComplaintsResponse(ResponseModel):  # Wrap role-scoped complaints.
    complaints: list[ComplaintResponse]  # Include subtype details.
    total: int  # Count results.


class RefundsResponse(ResponseModel):  # Reuse enriched refund complaints without inventing local transactions.
    refunds: list[ComplaintResponse]  # Include only refund requests for the seller's store.
    total: int  # Count requests.


class ReviewComplaint(RequestModel):  # Refunds require pending status; other types may be reviewed again.
    decision: Literal["approved", "rejected"]  # Keep review decisions explicit.


class ReviewResponse(ResponseModel):  # Confirm the atomic review and any wallet credit.
    complaint_id: int  # Identify the reviewed complaint.
    order_id: int  # Identify its order.
    customer_id: int  # Identify the credited customer when applicable.
    type: ComplaintType  # Describe the reviewed subtype.
    status: Literal["approved", "rejected"]  # Return the final decision.
    order_status: Literal["delivered_complaint"]  # Retain the permanent order state.
    refund_transaction: RefundTransaction | None  # Populate only for approved refunds.
    wallet_balance_vnd: Decimal | None  # Populate only when this review credited the wallet.

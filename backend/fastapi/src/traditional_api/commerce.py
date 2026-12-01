"""Expose the 32 deterministic storefront endpoints from the shared contract."""  # Never create a graph run from a form submission.

from decimal import Decimal  # Validate exact price filters.
from typing import Any, Literal  # Type public responses and sort choices.
from fastapi import APIRouter, Depends, Path, Query, Response  # Declare HTTP contracts.
from fastapi.exceptions import RequestValidationError  # Return the standard sanitized validation array.
from traditional_api.dependencies import current_account, no_request_body  # Share verified identity with compatibility routes.
from traditional_api.models import LoginRequest  # Reuse secret-safe login fields.
from traditional_api.commerce_models import AccountProfile, AddressesResponse, AddressFields, AddressResponse, CancellationResponse, Category, ComplaintResponse, ComplaintType, ComplaintsResponse, CreateComplaint, CreatedComplaintResponse, CreateItem, CreateOrder, CustomerRegistration, DefaultAddress, DefaultAddressResponse, Gender, ItemResponse, ItemsResponse, OrderResponse, OrdersResponse, OrderStatus, PaymentResponse, ProcessStatus, PublicItemResponse, RefundsResponse, ReviewComplaint, ReviewResponse, SellerItemsResponse, SellerOrderResponse, SellerOrderStatus, SellerRegistration, SellerStoreResponse, StoresResponse, TokenResponse, UpdateItem  # Keep OpenAPI response schemas explicit.
from traditional_services import addresses, catalog, complaints, orders  # Execute runtime-independent traditional_services.
from traditional_services.authentication import Account, issue_token, login, signup  # Reuse Argon2 and the shared token verifier.
from traditional_services.business import profile  # Load complete role-specific public details.
from traditional_services.errors import ServiceError  # Translate expected application failures.

router: APIRouter = APIRouter(prefix="/api")  # Mount alongside native Agent Server routes.


def registration(body: CustomerRegistration | SellerRegistration, role: Literal["customer", "seller"]) -> dict[str, Any]:  # Share atomic registration without accepting a role field.
    try:  # Preserve the legacy service while exposing the contract's canonical error code.
        account: Account = signup(**body.model_dump(exclude={"password"}), password=body.password.get_secret_value(), role=role)  # Hash without logging plaintext.
    except ServiceError as error:  # Adapt only the documented duplicate-email failure.
        if error.code == "email_registered":  # Keep legacy clients' error contract separate.
            raise ServiceError(409, "email_already_exists", str(error)) from None  # Avoid database details.
        raise  # Preserve other safe service failures.
    result: dict[str, Any] = issue_token(account)  # Issue after the aggregate committed.
    result["account"] = profile(account.account_id)  # Include the actual initial wallet or store.
    return result  # Let response models format decimal money.


def portal_login(body: LoginRequest, role: Literal["customer", "seller"]) -> dict[str, Any]:  # Verify the password before checking the selected portal.
    result: dict[str, Any] = login(email=str(body.email), password=body.password.get_secret_value(), expected_role=role)  # Never infer store ownership from email.
    result["account"] = profile(result["account"]["account_id"])  # Load current wallet and seller metadata.
    return result  # Keep token and account lifetimes explicit.


@router.post("/auth/customer/register", response_model=TokenResponse, status_code=201, tags=["Authentication"])  # Bind customer registration through the path.
def register_customer(body: CustomerRegistration) -> dict[str, Any]:  # Create account and initial wallet atomically.
    return registration(body, "customer")  # Return a usable token and profile.


@router.post("/auth/seller/register", response_model=TokenResponse, status_code=201, tags=["Authentication"])  # Bind seller registration through the path.
def register_seller(body: SellerRegistration) -> dict[str, Any]:  # Create one new store with the seller.
    return registration(body, "seller")  # Never claim an existing store.


@router.post("/auth/customer/login", response_model=TokenResponse, tags=["Authentication"])  # Keep login public.
def login_customer(body: LoginRequest) -> dict[str, Any]:  # Authenticate a customer account only.
    return portal_login(body, "customer")  # Reject valid seller credentials with wrong_role.


@router.post("/auth/seller/login", response_model=TokenResponse, tags=["Authentication"])  # Keep login public.
def login_seller(body: LoginRequest) -> dict[str, Any]:  # Authenticate a seller account only.
    return portal_login(body, "seller")  # Resolve the store through PostgreSQL.


@router.get("/auth/me", response_model=AccountProfile, tags=["Authentication"])  # Restore identity after a browser refresh.
def current_profile(account: Account = Depends(current_account)) -> dict[str, Any]:  # Return current database fields.
    return profile(account.account_id)  # Never return a password hash.


@router.post("/auth/logout", status_code=204, dependencies=[Depends(no_request_body)], tags=["Authentication"])  # Confirm client-side credential disposal.
def logout(account: Account = Depends(current_account)) -> Response:  # Keep token revocation outside this version.
    return Response(status_code=204)  # Do not cancel accepted backend work.


@router.get("/stores", response_model=StoresResponse, tags=["Storefront"])  # Allow guest storefront browsing.
def list_stores(q: str = Query(default="", max_length=200)) -> dict[str, Any]:  # Search actual stores.
    return catalog.stores(q)  # Exclude seller_notes from public output.


def enum_filters(values: list[str] | None, allowed: set[str], field: str) -> list[str]:  # Accept both repeated and comma-separated filters.
    result: list[str] = [part.strip() for value in values or [] for part in value.split(",")]  # Normalize browser query serialization.
    if any(value not in allowed for value in result):  # Reject unknown categories instead of silently ignoring them.
        raise RequestValidationError([{"loc": ("query", field), "msg": "Unsupported filter value.", "type": "enum"}])  # Match the standard validation envelope.
    return result  # Pass validated values to parameterized SQL.


@router.get("/items", response_model=ItemsResponse, tags=["Storefront"])  # Filter and paginate the real catalog.
def list_items(q: str = Query(default="", max_length=200), store_id: int | None = Query(default=None, gt=0), gender: list[str] | None = Query(default=None), cat: list[str] | None = Query(default=None), min_price_vnd: Decimal | None = Query(default=None, ge=0, allow_inf_nan=False), max_price_vnd: Decimal | None = Query(default=None, ge=0, allow_inf_nan=False), page: int = Query(default=1, ge=1), page_size: int = Query(default=8, ge=1, le=100)) -> dict[str, Any]:  # Preserve the documented query names.
    if min_price_vnd is not None and max_price_vnd is not None and min_price_vnd > max_price_vnd:  # Reject inverted price bounds.
        raise RequestValidationError([{"loc": ("query", "max_price_vnd"), "msg": "Maximum price must be at least the minimum price.", "type": "value_error"}])  # Return HTTP 422.
    return catalog.items(q=q, store_id=store_id, genders=enum_filters(gender, {"women", "men"}, "gender"), categories=enum_filters(cat, {"tee", "shirt", "polo", "skirt", "short", "tote"}, "cat"), minimum=min_price_vnd, maximum=max_price_vnd, page=page, page_size=page_size)  # Keep filtering server-owned.


@router.get("/items/{item_id}", response_model=PublicItemResponse, tags=["Storefront"])  # Load live price and stock on detail open.
def get_item(item_id: int = Path(gt=0)) -> dict[str, Any]:  # Validate positive identifiers.
    return catalog.item(item_id)  # Return an actual database item.


@router.get("/customer/addresses", response_model=AddressesResponse, tags=["Addresses"])  # Load the owned address book.
def list_addresses(account: Account = Depends(current_account)) -> dict[str, Any]:  # Enforce customer role in the service.
    return addresses.list_addresses(account)  # Sort the default first.


@router.post("/customer/addresses", response_model=AddressResponse, status_code=201, tags=["Addresses"])  # Create one saved address.
def create_address(body: AddressFields, account: Account = Depends(current_account)) -> dict[str, Any]:  # Reject caller-supplied ownership.
    return addresses.save_address(account, body.model_dump())  # Default district_name to null.


@router.put("/customer/addresses/{address_id}", response_model=AddressResponse, tags=["Addresses"])  # Replace editable address fields.
def replace_address(body: AddressFields, address_id: int = Path(gt=0), account: Account = Depends(current_account)) -> dict[str, Any]:  # Scope the write inside its transaction.
    return addresses.save_address(account, body.model_dump(), address_id)  # Preserve order address snapshots.


@router.delete("/customer/addresses/{address_id}", status_code=204, tags=["Addresses"])  # Delete one owned address.
def remove_address(address_id: int = Path(gt=0), account: Account = Depends(current_account)) -> Response:  # Never choose another default silently.
    addresses.delete_address(account, address_id)  # Return only after commit.
    return Response(status_code=204)  # Preserve the empty success body.


@router.patch("/customer/addresses/{address_id}/default", response_model=DefaultAddressResponse, tags=["Addresses"])  # Explicitly set or unset the flag.
def default_address(body: DefaultAddress, address_id: int = Path(gt=0), account: Account = Depends(current_account)) -> dict[str, Any]:  # Enforce the partial unique constraint.
    return addresses.save_address(account, body.model_dump(), address_id)  # Reject a competing existing default.


@router.post("/orders", response_model=OrderResponse, status_code=201, tags=["Orders"])  # Reserve inventory and create a pending order.
def create_order(body: CreateOrder, account: Account = Depends(current_account)) -> dict[str, Any]:  # Keep prices and identity server-owned.
    return orders.create_order(account, body.model_dump())  # Calculate the full total atomically.


@router.post("/orders/{order_id}/confirm-payment", response_model=PaymentResponse, dependencies=[Depends(no_request_body)], tags=["Orders"])  # Debit the customer wallet directly.
def pay_order(order_id: int = Path(gt=0), account: Account = Depends(current_account)) -> dict[str, Any]:  # Accept no client-authored payment amounts.
    return orders.pay_order(account, order_id)  # Commit debit and paid status together.


@router.get("/orders", response_model=OrdersResponse, tags=["Orders"])  # Read only the current customer's orders.
def customer_orders(status: OrderStatus | None = None, account: Account = Depends(current_account)) -> dict[str, Any]:  # Apply an optional status filter.
    return orders.list_orders(account, status=status)  # Return saved price snapshots.


@router.get("/orders/{order_id}", response_model=OrderResponse, tags=["Orders"])  # Inspect one owned order.
def customer_order(order_id: int = Path(gt=0), account: Account = Depends(current_account)) -> dict[str, Any]:  # Hide foreign identifiers.
    return orders.get_order(account, order_id)  # Return the latest order status.


@router.patch("/orders/{order_id}/cancel", response_model=CancellationResponse, dependencies=[Depends(no_request_body)], tags=["Orders"])  # Restore stock and any paid wallet amount once.
def cancel_order(order_id: int = Path(gt=0), account: Account = Depends(current_account)) -> dict[str, Any]:  # Race safely with payment and shipping.
    return orders.cancel_order(account, order_id)  # Keep all changes in one transaction.


@router.post("/complaints", response_model=CreatedComplaintResponse, status_code=201, tags=["Complaints"])  # Submit any supported complaint form.
def create_complaint(body: CreateComplaint, account: Account = Depends(current_account)) -> dict[str, Any]:  # Always enforce policy.
    return complaints.submit_complaint(account, **body.model_dump())  # Never create a review interrupt.


@router.get("/complaints", response_model=ComplaintsResponse, tags=["Complaints"])  # Load customer-owned requests.
def customer_complaints(type: ComplaintType | None = None, status: ProcessStatus | None = None, account: Account = Depends(current_account)) -> dict[str, Any]:  # Validate both filter enums.
    return complaints.list_complaints(account, kind=type, status=status)  # Scope before filtering.


@router.get("/complaints/{complaint_id}", response_model=ComplaintResponse, tags=["Complaints"])  # Inspect one owned complaint.
def customer_complaint(complaint_id: int = Path(gt=0), account: Account = Depends(current_account)) -> dict[str, Any]:  # Hide other customers' requests.
    return complaints.get_complaint(account, complaint_id)  # Return subtype and actual refund details.


@router.get("/seller/store", response_model=SellerStoreResponse, tags=["Seller"])  # Load the authenticated seller's private store profile.
def seller_profile(account: Account = Depends(current_account)) -> dict[str, Any]:  # Resolve ownership through the traditional_database.
    return catalog.store_profile(account)  # Expose notes only to the owning seller.


@router.get("/seller/items", response_model=SellerItemsResponse, tags=["Seller"])  # List store-owned inventory.
def seller_items(q: str = Query(default="", max_length=200), account: Account = Depends(current_account)) -> dict[str, Any]:  # Keep this separate from public catalog pages.
    return catalog.seller_items(account, q)  # Sort new items first.


@router.post("/seller/items", response_model=ItemResponse, status_code=201, tags=["Seller"])  # Create one owned item.
def add_item(body: CreateItem, account: Account = Depends(current_account)) -> dict[str, Any]:  # Reject store_id and derived-field overrides.
    return catalog.create_item(account, body.model_dump())  # Preserve declared image URLs.


@router.patch("/seller/items/{item_id}", response_model=ItemResponse, tags=["Seller"])  # Patch writable columns only.
def edit_item(body: UpdateItem, item_id: int = Path(gt=0), account: Account = Depends(current_account)) -> dict[str, Any]:  # Keep omitted image URLs intact.
    return catalog.update_item(account, item_id, body.model_dump(exclude_unset=True))  # Do not rewrite historical prices.


@router.delete("/seller/items/{item_id}", status_code=204, tags=["Seller"])  # Delete an unreferenced owned item.
def remove_item(item_id: int = Path(gt=0), account: Account = Depends(current_account)) -> Response:  # Translate historical references into a conflict.
    catalog.delete_item(account, item_id)  # Let the foreign key protect order history.
    return Response(status_code=204)  # Return no body on success.


@router.get("/seller/orders", response_model=OrdersResponse, tags=["Seller"])  # List only orders for this seller's store.
def seller_orders(status: OrderStatus | None = None, q: str = Query(default="", max_length=200), sort_by: Literal["created_desc", "created_asc", "amount_desc", "amount_asc", "id_desc"] = "created_desc", account: Account = Depends(current_account)) -> dict[str, Any]:  # Whitelist filter and sort values.
    return orders.list_orders(account, status=status, q=q, sort_by=sort_by, seller=True)  # Enforce tenant scope in SQL.


@router.patch("/seller/orders/{order_id}/status", response_model=SellerOrderResponse, tags=["Seller"])  # Fulfill only customer-paid orders.
def seller_advance(body: SellerOrderStatus, order_id: int = Path(gt=0), account: Account = Depends(current_account)) -> dict[str, Any]:  # Remove seller payment authority.
    return orders.advance_order(account, order_id, body.status)  # Permit paid-to-shipped-to-delivered only.


@router.get("/seller/complaints", response_model=ComplaintsResponse, tags=["Seller"])  # Load store-owned complaints of all types.
def seller_complaints(type: ComplaintType | None = None, status: ProcessStatus | None = None, sort_by: Literal["created_desc", "created_asc", "id_desc", "order_desc"] = "created_desc", account: Account = Depends(current_account)) -> dict[str, Any]:  # Preserve contract filters.
    return complaints.list_complaints(account, kind=type, status=status, sort_by=sort_by, seller=True)  # Scope through order.store_id.


@router.patch("/seller/complaints/{complaint_id}/review", response_model=ReviewResponse, tags=["Seller"])  # Review directly without an agent run.
def seller_review(body: ReviewComplaint, complaint_id: int = Path(gt=0), account: Account = Depends(current_account)) -> dict[str, Any]:  # Finalize a pending complaint once.
    return complaints.review_complaint(account, complaint_id=complaint_id, decision=body.decision)  # Record and credit approved refunds atomically.


@router.get("/seller/refunds", response_model=RefundsResponse, tags=["Seller"])  # Load real refund requests and transaction records.
def seller_refunds(status: ProcessStatus | None = None, sort_by: Literal["created_desc", "amount_desc", "amount_asc"] = "created_desc", account: Account = Depends(current_account)) -> dict[str, Any]:  # Keep refund filters server-side.
    result: dict[str, Any] = complaints.list_complaints(account, kind="refund", status=status, sort_by=sort_by, seller=True)  # Never infer refunds from local state.
    return {"refunds": result["complaints"], "total": result["total"]}  # Preserve the named refund envelope.

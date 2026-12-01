"""Check route coverage and strict contracts without provider or database access."""  # Keep fixtures synthetic.

from typing import Any  # Type invalid synthetic payloads.
import pytest  # Parametrize meaningful boundary cases.
from pydantic import ValidationError  # Verify HTTP schemas before services run.
from app import app  # Inspect the generated application OpenAPI contract.
from traditional_api.commerce_models import CreateComplaint, CreateOrder, CustomerRegistration, UpdateItem  # Validate public write boundaries.
from http_settings import configure_cors  # Check exact-origin deployment configuration.


def test_primary_route_inventory() -> None:  # Prevent silently missing a contract endpoint.
    schema: dict[str, Any] = app.openapi()  # Use actual generated operations rather than router internals.
    operations: set[tuple[str, str]] = {(method, path) for path, methods in schema["paths"].items() for method in methods if method in {"get", "post", "put", "patch", "delete"}}  # Count HTTP operations once.
    compatibility: set[tuple[str, str]] = {("get", "/api/health"), ("post", "/api/auth/signup"), ("post", "/api/auth/login"), ("post", "/api/request_customer_refund"), ("post", "/api/approve_customer_refund_complaint")}  # Preserve the existing interfaces.
    assert compatibility <= operations and len({operation for operation in operations - compatibility if not operation[1].startswith("/api/optimaval/")}) == 32  # Require every primary operation plus legacy compatibility.
    assert schema["components"]["schemas"]["AccountProfile"]["properties"]["wallet_balance_vnd"]  # Describe wallet fields in interactive docs.


@pytest.mark.parametrize("extra", [{"account_id": 99}, {"role": "seller"}, {"wallet_balance_vnd": "1"}])  # Reject authority supplied in registration bodies.
def test_registration_rejects_authority(extra: dict[str, Any]) -> None:  # Bind role through the route and funds through the service.
    with pytest.raises(ValidationError):  # Fail before any database operation.
        CustomerRegistration(name="Test", email="test@example.com", password="Password42!", **extra)  # Use a minimal valid registration otherwise.


def test_order_and_complaint_validation() -> None:  # Protect subtype and order-line integrity.
    with pytest.raises(ValidationError):  # Reject duplicate item identifiers.
        CreateOrder(receiver_name="Test", receiver_phone="0901234567", delivery_address="Test", items=[{"item_id": 1, "quantity": 1}, {"item_id": 1, "quantity": 2}])  # Keep one quantity per line.
    with pytest.raises(ValidationError):  # Reject unrelated delivery input.
        CreateComplaint(order_id=1, type="refund", description="Damaged", new_delivery_address="Other address")  # Prevent subtype ambiguity.
    with pytest.raises(ValidationError):  # Reject an empty partial update.
        UpdateItem()  # Do not perform silent no-op writes.
    assert UpdateItem(image_url=None).model_fields_set == {"image_url"}  # Allow deliberate image clearing.


@pytest.mark.parametrize("origin", ["*", "https://*.vercel.app", "https://site.vercel.app/path"])  # Reject broad or invalid CORS origins.
def test_cors_requires_exact_origins(monkeypatch: Any, origin: str) -> None:  # Keep Vercel previews explicitly enumerated.
    import json  # Build a synthetic runtime setting.
    monkeypatch.setenv("CORS_CONFIG", json.dumps({"allow_origins": [origin]}))  # Avoid reading any private configuration.
    with pytest.raises(ValueError, match="exact HTTP/HTTPS origins"):  # Fail before importing the server middleware.
        configure_cors()  # Validate the actual startup helper.

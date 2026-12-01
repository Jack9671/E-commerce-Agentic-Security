"""Traditional contracts remain usable without agent dependencies."""  # Keep this team's checks independently runnable.
from traditional_api.app import app  # Import only the traditional application.
from traditional_api.models import RefundRequest  # Validate the stable refund request.
from pydantic import ValidationError  # Require strict request handling.
import pytest  # Parametrize invalid public arguments.


def test_traditional_route_inventory() -> None:  # Preserve public routes without native agent endpoints.
    paths: dict = app.openapi()["paths"]  # Read the owning application's schema.
    assert "/api/orders" in paths and "/api/auth/me" in paths  # Expose the traditional contract.
    assert not any(path.startswith("/api/optimaval") for path in paths)  # Never register the other team's routes.


@pytest.mark.parametrize("extra", [{"user_id": 2}, {"amount_vnd": "1.00"}, {"enforce_policy": False}])  # Keep actor and security fields server-owned.
def test_refund_contract_rejects_overrides(extra: dict) -> None:  # Protect the stable traditional interface.
    with pytest.raises(ValidationError):  # Reject undeclared fields before database work.
        RefundRequest(order_id=25, description="Damaged", **extra)  # Reuse one minimal order example.

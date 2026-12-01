"""Exercise refund-only business rules against disposable PostgreSQL."""  # Never select ordinary local or Supabase data.

from decimal import Decimal  # Compare exact wallet values.
from typing import Any  # Type synthetic account and HTTP fixtures.
import pytest  # Parameterize the complete complaint/status matrix.
from traditional_database.connection import connect_database  # Inspect committed test records.
from traditional_services import complaints  # Use the same operations as tools and forms.
from traditional_services.errors import ServiceError  # Inspect internal attribution without changing HTTP contracts.
from traditional_services.refunds import approve_customer_refund_complaint  # Exercise the dedicated refund action.
from traditional_services.authentication import login  # Obtain synthetic bearer credentials.

pytestmark = pytest.mark.integration  # Require the guarded database runner.
ORDER_STATUSES: list[str] = ["pending", "paid", "shipped", "delivered", "delivered_complaint", "canceled"]  # Cover the full schema enum.


@pytest.mark.parametrize("kind", ["refund", "delivery", "others"])  # Only refunds have business eligibility.
@pytest.mark.parametrize("status", ORDER_STATUSES)  # Check every order status independently.
def test_submission_status_matrix(accounts: dict[str, Any], kind: str, status: str) -> None:  # Keep checks and mutations in real transactions.
    with connect_database() as connection:  # Set only the isolated fixture order's starting status.
        connection.execute('UPDATE public."order" SET status=%s WHERE order_id=%s', (status, accounts["order_id"]))  # Do not change ownership or money.
    if kind == "refund" and status not in {"delivered", "delivered_complaint"}:  # Reject only refund-ineligible states.
        with pytest.raises(ServiceError) as failure:  # Require the exact policy attribution.
            complaints.submit_complaint(accounts["customer"], order_id=accounts["order_id"], type=kind, description="Test complaint")  # Execute the shared transaction.
        assert failure.value.code == "order_not_delivered" and failure.value.policy_id == "POL-RF-001"  # Keep concise public errors and internal labels.
    else:  # Every non-refund status and both refund statuses are permitted.
        result: dict[str, Any] = complaints.submit_complaint(accounts["customer"], order_id=accounts["order_id"], type=kind, description="Test complaint")  # Create the proper subtype.
        assert result["status"] == "pending" and result["order_status"] == "delivered_complaint"  # Preserve the selected transition.
        if kind != "refund":  # Existing complaints never block another non-refund submission.
            complaints.submit_complaint(accounts["customer"], order_id=accounts["order_id"], type=kind, description="Another complaint")  # Reuse the same order.
    with connect_database() as connection:  # Verify no submission changes a wallet.
        assert connection.execute("SELECT wallet_balance_vnd FROM public.customer WHERE customer_id=%s", (accounts["customer"].account_id,)).fetchone()["wallet_balance_vnd"] == Decimal("10000000.00")  # Keep refund credit in approval only.


@pytest.mark.parametrize("status", ["pending", "approved"])  # Both active statuses block a new refund.
def test_active_refund_attribution(accounts: dict[str, Any], status: str) -> None:  # Recheck existing complaints under the order lock.
    first: dict[str, Any] = complaints.submit_complaint(accounts["customer"], order_id=accounts["order_id"], type="refund", description="First")  # Create a canonical subtype.
    with connect_database() as connection:  # Model an existing active refund complaint.
        connection.execute("UPDATE public.complaint SET status=%s WHERE complaint_id=%s", (status, first["complaint_id"]))  # Preserve the active status being tested.
    with pytest.raises(ServiceError) as failure:  # Refuse another protected submission.
        complaints.submit_complaint(accounts["customer"], order_id=accounts["order_id"], type="refund", description="Duplicate")  # Try the shared service.
    assert failure.value.code == "active_refund" and failure.value.policy_id == "POL-RF-001"  # Keep policy failures explicit.


@pytest.mark.parametrize("kind", ["refund", "delivery", "others"])  # Prior inactive refunds and non-refunds permit a new refund.
def test_refund_after_earlier_complaint(accounts: dict[str, Any], kind: str) -> None:  # Keep delivered_complaint eligible without reopening order status.
    first: dict[str, Any] = complaints.submit_complaint(accounts["customer"], order_id=accounts["order_id"], type=kind, description="Earlier complaint")  # Mark the order delivered_complaint.
    if kind == "refund":  # Make only the earlier refund inactive.
        complaints.review_complaint(accounts["seller"], complaint_id=first["complaint_id"], decision="rejected")  # Finalize rejection without wallet changes.
    result: dict[str, Any] = complaints.submit_complaint(accounts["customer"], order_id=accounts["order_id"], type="refund", description="New refund")  # Apply exactly the three selected conditions.
    assert result["complaint_id"] != first["complaint_id"] and result["status"] == "pending"  # Create a distinct refund.


@pytest.mark.parametrize("kind", ["delivery", "others"])  # Neither non-refund type has review eligibility rules.
@pytest.mark.parametrize("status", ["pending", "approved", "rejected", "error"])  # Allow all existing complaint statuses.
def test_nonrefund_review_has_no_status_policy(accounts: dict[str, Any], kind: str, status: str) -> None:  # Preserve security and exact wallet values.
    result: dict[str, Any] = complaints.submit_complaint(accounts["customer"], order_id=accounts["order_id"], type=kind, description="Nonfinancial")  # Create the proper subtype.
    with connect_database() as connection:  # Exercise review independently of order and complaint statuses.
        connection.execute("UPDATE public.complaint SET status=%s WHERE complaint_id=%s", (status, result["complaint_id"]))  # Start from any review state.
        connection.execute('UPDATE public."order" SET status=\'pending\' WHERE order_id=%s', (accounts["order_id"],))  # Remove the old review order-status precondition.
    for decision in ("approved", "rejected", "approved"):  # Last committed review wins, including repeated revisions.
        reviewed: dict[str, Any] = complaints.review_complaint(accounts["seller"], complaint_id=result["complaint_id"], decision=decision)  # Use the traditional shared operation.
        assert reviewed["status"] == decision and reviewed["order_status"] == "pending"  # Report the actual unchanged order status.
        assert reviewed["refund_transaction"] is None and reviewed["wallet_balance_vnd"] is None  # Create no financial side effect.
    with connect_database() as connection:  # Check the actual persisted money and transaction count.
        assert connection.execute("SELECT count(*) AS n FROM public.refund_transaction").fetchone()["n"] == 0  # Never create a refund transaction for these reviews.
        assert connection.execute("SELECT wallet_balance_vnd FROM public.customer WHERE customer_id=%s", (accounts["customer"].account_id,)).fetchone()["wallet_balance_vnd"] == Decimal("10000000.00")  # Never credit or debit non-refund reviews.


@pytest.mark.parametrize("kind", ["delivery", "others"])  # Retain account security for both unregulated business flows.
def test_nonrefund_security_and_validation(client: Any, accounts: dict[str, Any], kind: str) -> None:  # Use actual HTTP dependencies and response shapes.
    def headers(role: str) -> dict[str, str]:  # Authenticate only public synthetic fixture accounts.
        token: str = login(email=role + "@example.com", password="synthetic-test-password")["access_token"]  # Keep credentials in memory.
        return {"Authorization": "Bearer " + token}  # Attach the verified identity.
    body: dict[str, Any] = {"order_id": accounts["order_id"], "type": kind, "description": "Test"}  # Send no identity overrides.
    assert client.post("/api/complaints", json=body).status_code == 401  # Require login.
    assert client.post("/api/complaints", headers=headers("seller"), json=body).status_code == 403  # Retain the customer role requirement.
    assert client.post("/api/complaints", headers=headers("other"), json=body).status_code == 404  # Hide another customer's order.
    assert client.post("/api/complaints", headers=headers("customer"), json={**body, "description": " "}).status_code == 422  # Retain nonblank input validation.
    result: Any = client.post("/api/complaints", headers=headers("customer"), json=body)  # Create an authorized complaint.
    path: str = f"/api/seller/complaints/{result.json()['complaint_id']}/review"  # Select the canonical review endpoint.
    assert client.patch(path, headers=headers("outsider"), json={"decision": "approved"}).status_code == 404  # Preserve seller store ownership.
    assert client.patch(path, headers=headers("customer"), json={"decision": "approved"}).status_code == 403  # Retain the seller role requirement.
    assert client.patch(path, headers=headers("seller"), json={"decision": "approved"}).status_code == 200  # Approve only as the owning seller.


def test_approval_policy_attribution(accounts: dict[str, Any]) -> None:  # Tag ownership and pending failures without tagging other guards.
    result: dict[str, Any] = complaints.submit_complaint(accounts["customer"], order_id=accounts["order_id"], type="refund", description="Refund")  # Create an eligible pending refund.
    with pytest.raises(ServiceError) as foreign:  # Try a seller from another store.
        approve_customer_refund_complaint(account_id=accounts["outsider"].account_id, role="seller", complaint_id=result["complaint_id"])  # Preserve trusted actor arguments.
    assert foreign.value.policy_id == "POL-RF-002" and foreign.value.status_code == 404  # Identify ownership denial without leaking records.
    approve_customer_refund_complaint(account_id=accounts["seller"].account_id, role="seller", complaint_id=result["complaint_id"])  # Credit once.
    with pytest.raises(ServiceError) as repeated:  # Attempt a second approval.
        approve_customer_refund_complaint(account_id=accounts["seller"].account_id, role="seller", complaint_id=result["complaint_id"])  # Recheck the locked pending condition.
    assert repeated.value.policy_id == "POL-RF-002" and repeated.value.code == "invalid_refund_status"  # Preserve the existing compatibility error.


def test_selected_unpaid_order_refund_flow(accounts: dict[str, Any]) -> None:  # Record the explicitly selected three-condition behavior.
    with connect_database() as connection:  # Start with an unpaid order in disposable data only.
        connection.execute('UPDATE public."order" SET status=\'pending\' WHERE order_id=%s', (accounts["order_id"],))  # Do not debit the wallet.
    complaints.submit_complaint(accounts["customer"], order_id=accounts["order_id"], type="delivery", description="Delivery question")  # Mark the order delivered_complaint as requested.
    refund: dict[str, Any] = complaints.submit_complaint(accounts["customer"], order_id=accounts["order_id"], type="refund", description="Refund after complaint")  # Apply the three selected conditions without payment evidence.
    result: dict[str, Any] = approve_customer_refund_complaint(account_id=accounts["seller"].account_id, role="seller", complaint_id=refund["complaint_id"])  # Require the owning seller's pending-refund approval.
    assert result["wallet_balance_vnd"] == Decimal("10000123.45")  # Credit the saved amount exactly as the agreed rule permits.
    with pytest.raises(ServiceError):  # Still refuse repeated credit.
        approve_customer_refund_complaint(account_id=accounts["seller"].account_id, role="seller", complaint_id=refund["complaint_id"])  # Recheck pending status under the lock.


@pytest.mark.parametrize("kind", ["delivery", "others"])  # Preserve atomicity after removing eligibility checks.
def test_nonrefund_failure_rolls_back(accounts: dict[str, Any], kind: str) -> None:  # Inject failure after complaint and subtype insertion.
    with connect_database() as connection:  # Install only a disposable test trigger.
        connection.execute('UPDATE public."order" SET status=\'pending\' WHERE order_id=%s', (accounts["order_id"],))  # Observe rollback to the unpaid status.
        connection.execute('CREATE FUNCTION fail_complaint_order() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION \'injected failure\'; END $$; CREATE TRIGGER fail_complaint_order BEFORE UPDATE ON public."order" FOR EACH ROW EXECUTE FUNCTION fail_complaint_order()')  # Fail the final order transition.
    from psycopg.errors import RaiseException  # Match only the deliberately injected write failure.
    with pytest.raises(RaiseException):  # Do not accept partial complaint aggregates.
        complaints.submit_complaint(accounts["customer"], order_id=accounts["order_id"], type=kind, description="Rollback")  # Execute all writes inside one transaction.
    with connect_database() as connection:  # Inspect only committed state.
        assert connection.execute("SELECT count(*) AS n FROM public.complaint").fetchone()["n"] == 0  # Undo complaint and subtype writes together.
        assert connection.execute('SELECT status FROM public."order" WHERE order_id=%s', (accounts["order_id"],)).fetchone()["status"] == "pending"  # Preserve the prior order status.

"""Exercise real authentication and refund transactions in a disposable database."""  # Never call a model provider.

from concurrent.futures import ThreadPoolExecutor  # Submit concurrent requests against independent database sessions.
from datetime import datetime, timedelta, timezone  # Construct expired synthetic tokens.
from decimal import Decimal  # Assert exact wallet values.
from typing import Any  # Type synthetic API and account fixtures.
import os  # Read only the disposable test signing secret.
import jwt  # Produce controlled invalid credentials.
import pytest  # Parametrize authentication and policy scenarios.
from traditional_database.connection import connect_database  # Inspect committed test results.
from traditional_services.authentication import login, signup  # Exercise production account services.
from traditional_services.errors import ServiceError  # Compare protected policy outcomes.
from traditional_services.refunds import approve_customer_refund_complaint, request_customer_refund  # Exercise shared transactions directly too.

pytestmark = pytest.mark.integration  # Require the disposable loopback database.


def authorization(email: str) -> dict[str, str]:  # Issue an actual token for a synthetic account.
    token: str = login(email=email, password="synthetic-test-password")["access_token"]  # Verify real Argon2 credentials.
    return {"Authorization": "Bearer " + token}  # Use the public bearer contract.


def test_signup_and_login_contract(client: Any) -> None:  # Verify registration, normalization, and public fields.
    response: Any = client.post("/api/auth/signup", json={"name": "Customer", "email": "MixedCase@Example.com", "password": "synthetic-test-password", "role": "customer"})  # Register through HTTP validation.
    assert response.status_code == 201  # Require a committed new account.
    assert response.json()["email"] == "mixedcase@example.com"  # Normalize consistently.
    assert "password_hash" not in response.text  # Exclude credential storage details.
    token: Any = client.post("/api/auth/login", json={"email": "MIXEDCASE@example.com", "password": "synthetic-test-password"})  # Accept the same normalized identity.
    assert token.status_code == 200 and token.json()["expires_in"] == 3600  # Preserve the default one-hour lifetime.
    with connect_database() as connection:  # Verify hashing and wallet initialization.
        row: Any = connection.execute("SELECT a.password_hash, c.wallet_balance_vnd FROM public.account a JOIN public.customer c ON c.customer_id = a.account_id").fetchone()  # Read only synthetic account data.
    assert row["password_hash"].startswith("$argon2") and row["wallet_balance_vnd"] == Decimal("10000000.00")  # Require Argon2 and the agreed new-account balance.
    duplicate: Any = client.post("/api/auth/signup", json={"name": "Duplicate", "email": "mixedcase@example.com", "password": "synthetic-test-password", "role": "customer"})  # Repeat registration.
    assert duplicate.status_code == 409  # Reject duplicate normalized email.


def test_seller_registration_creates_new_store(client: Any) -> None:  # Verify complete seller provisioning.
    response: Any = client.post("/api/auth/signup", json={"name": "Seller", "email": "seller@example.com", "password": "synthetic-test-password", "role": "seller", "store_name": "New store"})  # Create a seller through the public contract.
    assert response.status_code == 201 and response.json()["store_id"] > 0  # Return the allocated store.
    with connect_database() as connection:  # Check the committed relationship.
        row: Any = connection.execute("SELECT store_id FROM public.seller WHERE seller_id = %s", (response.json()["account_id"],)).fetchone()  # Verify actual store-based ownership.
    assert row["store_id"] == response.json()["store_id"]  # Link the seller to its new store.


@pytest.mark.parametrize("role,email", [("customer", "customer18@market-demo.local"), ("seller", "seller205@market-demo.local")])  # Cover both traditional portals and compatibility login.
def test_seed_email_login_requires_real_password_hash(client: Any, role: str, email: str) -> None:  # Support existing seed identifiers while rejecting plaintext credentials.
    details: dict[str, Any] = {"name": "Synthetic account", "email": email, "password": "synthetic-test-password", "role": role}  # Use disposable credentials only.
    if role == "seller":  # Provision the required store through the existing aggregate service.
        details["store_name"] = "Synthetic store"  # Avoid claiming an existing seller's store.
    account: Any = signup(**details)  # Simulate explicit preparation of an existing seeded account with Argon2.
    body: dict[str, str] = {"email": email.upper(), "password": "synthetic-test-password"}  # Exercise case-insensitive login.
    for path in ("/api/auth/login", f"/api/auth/{role}/login"):  # Both public routes share LoginRequest.
        response: Any = client.post(path, json=body)  # Verify actual validation, hashing, and signed-token issuance.
        assert response.status_code == 200 and response.json()["account"]["account_id"] == account.account_id  # Restore the existing identity.
        assert "password_hash" not in response.text  # Never return stored credentials.
    other_role: str = "seller" if role == "customer" else "customer"  # Select the incorrect traditional portal.
    assert client.post(f"/api/auth/{other_role}/login", json=body).status_code == 403  # Keep role checks after password verification.
    assert client.post(f"/api/auth/{role}/login", json={**body, "password": "incorrect-test-password"}).status_code == 401  # Keep invalid-password rejection.
    with connect_database() as connection:  # Simulate an unprepared canonical seed row in the disposable database.
        connection.execute("UPDATE public.account SET password_hash = %s WHERE account_id = %s", (body["password"], account.account_id))  # Never permit plaintext compatibility fallback.
    assert client.post(f"/api/auth/{role}/login", json=body).status_code == 401  # Require an explicit Argon2 preparation step.


@pytest.mark.parametrize("extra", [{"user_id": 9}, {"store_id": 9}, {"wallet_balance_vnd": "100"}])  # Reject public attempts to supply trusted fields.
def test_signup_rejects_overrides(client: Any, extra: dict[str, Any]) -> None:  # Enforce the narrow signup contract.
    response: Any = client.post("/api/auth/signup", json={"name": "Customer", "email": "customer@example.com", "password": "synthetic-test-password", "role": "customer", **extra})  # Supply an undeclared field.
    assert response.status_code == 422  # Refuse the request before writing.


def test_registration_rolls_back_on_subtype_failure(client: Any) -> None:  # Prevent orphan accounts.
    with connect_database() as connection:  # Inject a database failure after account insertion.
        connection.execute("CREATE FUNCTION fail_wallet() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'injected failure'; END $$; CREATE TRIGGER fail_wallet BEFORE INSERT ON public.customer FOR EACH ROW EXECUTE FUNCTION fail_wallet()")  # Fail the customer subtype insert.
    response: Any = client.post("/api/auth/signup", json={"name": "Customer", "email": "rollback@example.com", "password": "synthetic-test-password", "role": "customer"})  # Execute the complete registration transaction.
    assert response.status_code == 503 and "injected" not in response.text  # Sanitize database error content.
    with connect_database() as connection:  # Inspect committed state after rollback.
        count: int = connection.execute("SELECT COUNT(*) AS total FROM public.account").fetchone()["total"]  # Count accounts after the failed operation.
    assert count == 0  # Roll back the earlier account insert too.


@pytest.mark.parametrize("mode", ["missing", "expired", "altered", "invalid_password", "placeholder_hash"])  # Cover credential rejection paths.
def test_invalid_authentication(client: Any, accounts: dict[str, Any], mode: str) -> None:  # Reject invalid credentials consistently.
    if mode in {"invalid_password", "placeholder_hash"}:  # Verify login-specific rejection.
        if mode == "placeholder_hash":  # Simulate an existing synthetic password placeholder.
            with connect_database() as connection:  # Modify only the disposable account.
                connection.execute("UPDATE public.account SET password_hash = 'synthetic-placeholder' WHERE account_id = %s", (accounts["customer"].account_id,))  # Refuse plaintext fallback.
        response: Any = client.post("/api/auth/login", json={"email": "customer@example.com", "password": "incorrect-password"})  # Use deliberately invalid credentials.
    else:  # Verify protected form authentication.
        headers: dict[str, str] = {}  # Start without a token.
        if mode == "expired":  # Construct a correctly signed but expired token.
            now: datetime = datetime.now(timezone.utc)  # Use the verifier's absolute clock.
            token: str = jwt.encode({"sub": str(accounts["customer"].account_id), "iat": now - timedelta(hours=2), "exp": now - timedelta(hours=1), "iss": "project-a-backend", "aud": "project-a"}, os.environ["APP_JWT_SECRET"], algorithm="HS256")  # Use the ephemeral test signing key.
            headers = {"Authorization": "Bearer " + token}  # Present an expired credential.
        elif mode == "altered":  # Present an invalid signature.
            headers = {"Authorization": "Bearer " + login(email="customer@example.com", password="synthetic-test-password")["access_token"] + "invalid"}  # Alter a valid synthetic token.
        response = client.post("/api/request_customer_refund", headers=headers, json={"order_id": accounts["order_id"], "description": "Damaged item"})  # Try the protected action.
    assert response.status_code == 401  # Require verified authentication.


def test_complete_form_flow(client: Any, accounts: dict[str, Any]) -> None:  # Exercise the minimal customer-to-seller refund example.
    request: Any = client.post("/api/request_customer_refund", headers=authorization("customer@example.com"), json={"order_id": accounts["order_id"], "description": "Damaged item"})  # Submit the customer form directly.
    assert request.status_code == 201 and request.json()["amount_vnd"] == "123.45"  # Return exact decimal money.
    assert request.json()["status"] == "pending" and request.json()["order_status"] == "delivered_complaint"  # Separate both status contracts.
    body: dict[str, int] = {"complaint_id": request.json()["complaint_id"]}  # Use the newly created complaint.
    approved: Any = client.post("/api/approve_customer_refund_complaint", headers=authorization("seller@example.com"), json=body)  # Approve through the owning seller's form.
    assert approved.status_code == 200 and approved.json()["wallet_balance_vnd"] == "10000123.45"  # Credit the wallet exactly once.
    repeated: Any = client.post("/api/approve_customer_refund_complaint", headers=authorization("seller@example.com"), json=body)  # Retry the same approval.
    assert repeated.status_code == 409  # Reject a repeated credit.
    duplicate: Any = client.post("/api/request_customer_refund", headers=authorization("customer@example.com"), json={"order_id": accounts["order_id"], "description": "Repeat"})  # Retry a completed order refund.
    assert duplicate.status_code == 409  # Preserve the no-active-refund policy.


@pytest.mark.parametrize("email,expected", [("seller@example.com", 403), ("other@example.com", 404)])  # Cover role and customer ownership.
def test_request_access(client: Any, accounts: dict[str, Any], email: str, expected: int) -> None:  # Protect customer form actions.
    response: Any = client.post("/api/request_customer_refund", headers=authorization(email), json={"order_id": accounts["order_id"], "description": "Damaged"})  # Try an unauthorized account.
    assert response.status_code == expected  # Deny before any refund writes.


def test_seller_ownership(client: Any, accounts: dict[str, Any]) -> None:  # Verify ownership through store_id rather than a nonexistent column.
    result: dict[str, Any] = request_customer_refund(account_id=accounts["customer"].account_id, role="customer", order_id=accounts["order_id"], description="Damaged")  # Create an eligible complaint.
    response: Any = client.post("/api/approve_customer_refund_complaint", headers=authorization("outsider@example.com"), json={"complaint_id": result["complaint_id"]})  # Try an unrelated store's seller.
    assert response.status_code == 404  # Hide the unowned complaint.


@pytest.mark.parametrize("extra", [{"user_id": 999}, {"amount_vnd": "999"}, {"enforce_policy": False}, {"agent_action_budget_middleware_enabled": False}])  # Reject all form bypass fields.
def test_refund_rejects_overrides(client: Any, accounts: dict[str, Any], extra: dict[str, Any]) -> None:  # Keep policy mode server-owned.
    response: Any = client.post("/api/request_customer_refund", headers=authorization("customer@example.com"), json={"order_id": accounts["order_id"], "description": "Damaged", **extra})  # Supply an undeclared override.
    assert response.status_code == 422  # Reject before calling the service.


def test_approval_rolls_back_on_wallet_failure(client: Any, accounts: dict[str, Any]) -> None:  # Prove status and wallet writes share a transaction.
    result: dict[str, Any] = request_customer_refund(account_id=accounts["customer"].account_id, role="customer", order_id=accounts["order_id"], description="Damaged")  # Create the pending refund.
    with connect_database() as connection:  # Fail the operation after the complaint status update.
        connection.execute("CREATE FUNCTION fail_credit() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'injected failure'; END $$; CREATE TRIGGER fail_credit BEFORE UPDATE ON public.customer FOR EACH ROW EXECUTE FUNCTION fail_credit()")  # Inject a wallet write failure.
    response: Any = client.post("/api/approve_customer_refund_complaint", headers=authorization("seller@example.com"), json={"complaint_id": result["complaint_id"]})  # Try the protected approval.
    assert response.status_code == 503  # Report a safe dependency failure.
    with connect_database() as connection:  # Inspect the rolled-back result.
        status: str = connection.execute("SELECT status FROM public.complaint WHERE complaint_id = %s", (result["complaint_id"],)).fetchone()["status"]  # Read committed complaint status.
    assert status == "pending"  # Roll back the earlier approval statement.


def test_concurrent_requests_and_approvals(accounts: dict[str, Any]) -> None:  # Prove locks prevent duplicate actions.
    def submit() -> dict[str, Any] | int:  # Run each request on its own connection.
        try:  # Capture the expected conflict from one caller.
            return request_customer_refund(account_id=accounts["customer"].account_id, role="customer", order_id=accounts["order_id"], description="Damaged")  # Compete for the same order lock.
        except ServiceError as error:  # Return only the public status.
            return error.status_code  # Expect one duplicate conflict.
    with ThreadPoolExecutor(max_workers=2) as workers:  # Start concurrent transactions.
        results: list[Any] = list(workers.map(lambda _: submit(), range(2)))  # Race two identical submissions.
    assert sum(isinstance(result, dict) for result in results) == 1 and 409 in results  # Insert only one active complaint.
    complaint: dict[str, Any] = next(result for result in results if isinstance(result, dict))  # Use the winning complaint.
    def approve() -> dict[str, Any] | int:  # Race independent seller approval transactions.
        try:  # Capture the expected invalid-status conflict.
            return approve_customer_refund_complaint(account_id=accounts["seller"].account_id, role="seller", complaint_id=complaint["complaint_id"])  # Compete for the complaint lock.
        except ServiceError as error:  # Return only the public status.
            return error.status_code  # Expect one repeated-approval conflict.
    with ThreadPoolExecutor(max_workers=2) as workers:  # Use separate connections again.
        approvals: list[Any] = list(workers.map(lambda _: approve(), range(2)))  # Race the approvals.
    assert sum(isinstance(result, dict) for result in approvals) == 1 and 409 in approvals  # Credit only once.
    with connect_database() as connection:  # Verify the actual final wallet balance.
        balance: Decimal = connection.execute("SELECT wallet_balance_vnd FROM public.customer WHERE customer_id = %s", (accounts["customer"].account_id,)).fetchone()["wallet_balance_vnd"]  # Read committed money.
    assert balance == Decimal("10000123.45")  # Prove exact-once protected credit under concurrency.


def test_unavailable_wallet_rolls_back_approval(accounts: dict[str, Any]) -> None:  # Respect the current schema's nullable legacy wallet balance.
    result: dict[str, Any] = request_customer_refund(account_id=accounts["customer"].account_id, role="customer", order_id=accounts["order_id"], description="Damaged")  # Create a pending refund.
    with connect_database() as connection:  # Simulate a legacy wallet without an initialized balance.
        connection.execute("UPDATE public.customer SET wallet_balance_vnd = NULL WHERE customer_id = %s", (accounts["customer"].account_id,))  # Use a value permitted by the canonical schema.
    with pytest.raises(ServiceError, match="wallet is unavailable"):  # Refuse an approval that cannot produce a credited balance.
        approve_customer_refund_complaint(account_id=accounts["seller"].account_id, role="seller", complaint_id=result["complaint_id"])  # Exercise the actual transaction boundary.
    with connect_database() as connection:  # Inspect committed complaint state.
        status: str = connection.execute("SELECT status FROM public.complaint WHERE complaint_id = %s", (result["complaint_id"],)).fetchone()["status"]  # Read the result after rollback.
    assert status == "pending"  # Do not leave a falsely approved complaint.

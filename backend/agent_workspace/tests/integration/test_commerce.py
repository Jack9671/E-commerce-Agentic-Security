"""Verify all traditional API flows and money/stock invariants on disposable PostgreSQL."""  # Never load cloud credentials or call model providers.

from concurrent.futures import ThreadPoolExecutor  # Race independent transactions.
from decimal import Decimal  # Assert exact monetary values.
from typing import Any, Callable  # Type clients, fixtures, and concurrent operations.
import pytest  # Mark database tests explicitly.
from traditional_database.connection import connect_database  # Inspect committed disposable records.
from traditional_services import catalog, complaints, orders  # Exercise production transaction services.
from traditional_services.authentication import Account, login  # Use real Argon2-backed identity.
from traditional_services.errors import ServiceError  # Capture expected race conflicts.

pytestmark = pytest.mark.integration  # Require the guarded loopback runner.
PASSWORD: str = "SyntheticPassword42!"  # Use a public test-only password.
SHIPPING: dict[str, str] = {"receiver_name": "Test Customer", "receiver_phone": "0901234567", "delivery_address": "Test street, Test ward, Test province"}  # Reuse one minimal shipping example.
ADDRESS: dict[str, Any] = {"label": "Home", "is_default": True, "receiver_name": "Test Customer", "phone": "0901234567", "province_name": "Test province", "district_name": None, "ward_name": "Test ward", "street": "Test street"}  # Match the canonical address schema.


def headers(email: str) -> dict[str, str]:  # Authenticate synthetic fixture accounts.
    return {"Authorization": "Bearer " + login(email=email, password="synthetic-test-password")["access_token"]}  # Use the real shared verifier.


def seed_item(accounts: dict[str, Any], *, price: str = "100000.00", stock: int = 10) -> dict[str, Any]:  # Create real inventory through its service.
    return catalog.create_item(accounts["seller"], {"name": "Cotton Tee Test", "current_price_vnd": Decimal(price), "stock_quantity": stock, "image_url": "https://example.com/item.png"})  # Bind store ownership on the server.


def reserve(accounts: dict[str, Any], item_id: int, quantity: int = 1) -> dict[str, Any]:  # Create a pending order with a price snapshot.
    return orders.create_order(accounts["customer"], {**SHIPPING, "items": [{"item_id": item_id, "quantity": quantity}]})  # Let the service compute the total.


def race(operation: Callable[[], Any]) -> Any:  # Return only expected conflicts from competing transactions.
    try:  # Do not hide unexpected database or programming failures.
        return operation()  # Use a fresh pooled session inside each service call.
    except ServiceError as error:  # Expose the expected safe status to the test.
        return error.status_code  # Conflicting duplicate writes should return 409.


def test_all_primary_endpoints_and_wallet_round_trip(client: Any) -> None:  # Cover the complete contract using real HTTP validation.
    customer: Any = client.post("/api/auth/customer/register", json={"name": "Customer", "email": "customer-new@example.com", "password": PASSWORD})  # Register with no role or balance override.
    seller: Any = client.post("/api/auth/seller/register", json={"name": "Seller", "email": "seller-new@example.com", "password": PASSWORD, "store_name": "Real Test Store", "store_address": "Test store address", "seller_notes": "Private test note"})  # Create the entire seller aggregate.
    assert customer.status_code == seller.status_code == 201  # Require atomic registration success.
    assert customer.json()["account"]["wallet_balance_vnd"] == "10000000.00"  # Apply the new registration rule.
    assert customer.json()["expires_in"] == 3600 and seller.json()["account"]["store_id"] > 0  # Include lifetime and real ownership.
    ch: dict[str, str] = {"Authorization": "Bearer " + customer.json()["access_token"]}  # Authorize the customer tab.
    sh: dict[str, str] = {"Authorization": "Bearer " + seller.json()["access_token"]}  # Authorize an independent seller tab.
    for role in ("customer", "seller"):  # Exercise both dedicated login endpoints.
        response: Any = client.post(f"/api/auth/{role}/login", json={"email": f"{role}-new@example.com", "password": PASSWORD})  # Verify actual password hashes.
        assert response.status_code == 200 and response.json()["account"]["role"] == role  # Return the correct portal profile.
    assert client.get("/api/auth/me", headers=ch).json()["customer_id"] == customer.json()["account"]["account_id"]  # Restore authoritative account identity.
    assert client.get("/api/seller/store", headers=sh).json()["seller_notes"] == "Private test note"  # Keep notes restricted to the owning seller.
    item: Any = client.post("/api/seller/items", headers=sh, json={"name": "Cotton Tee Test", "current_price_vnd": "100000.00", "stock_quantity": 4, "image_url": None})  # Create writable fields only.
    assert item.status_code == 201 and item.json()["cat"] == "tee" and item.json()["gender"] == "women"  # Derive presentation fields without schema changes.
    item_id: int = item.json()["item_id"]  # Reuse the allocated item.
    directory: Any = client.get("/api/stores?q=Real").json()  # Search real store data publicly.
    assert directory["total"] == 1 and "seller_notes" not in str(directory)  # Exclude internal notes.
    listing: Any = client.get("/api/items?gender=women&cat=tee&page_size=1").json()  # Exercise filters and page metadata.
    assert listing["total"] == 1 and listing["items"][0]["current_price_vnd"] == "100000.00"  # Preserve exact money.
    assert client.get(f"/api/items/{item_id}").json()["stock_quantity"] == 4  # Read live product details.
    assert client.get("/api/seller/items?q=Cotton", headers=sh).json()["total"] == 1  # Query seller inventory separately.
    assert client.patch(f"/api/seller/items/{item_id}", headers=sh, json={"image_url": "https://example.com/real.png"}).status_code == 200  # Preserve actual image URL edits.
    address: Any = client.post("/api/customer/addresses", headers=ch, json=ADDRESS)  # Create an owned saved address.
    assert address.status_code == 201 and address.json()["district_name"] is None  # Preserve nullable district data.
    address_id: int = address.json()["address_id"]  # Reuse the allocated address.
    assert client.get("/api/customer/addresses", headers=ch).json()["addresses"][0]["address_id"] == address_id  # Load only owned addresses.
    assert client.put(f"/api/customer/addresses/{address_id}", headers=ch, json={**ADDRESS, "street": "Edited test street"}).status_code == 200  # Replace editable fields.
    assert client.patch(f"/api/customer/addresses/{address_id}/default", headers=ch, json={"is_default": False}).json()["is_default"] is False  # Explicitly unset the default.
    created: Any = client.post("/api/orders", headers=ch, json={**SHIPPING, "items": [{"item_id": item_id, "quantity": 1}]})  # Reserve stock before payment.
    assert created.status_code == 201 and created.json()["total_amount_vnd"] == "130000.00"  # Add one fixed shipping fee.
    order_id: int = created.json()["order_id"]  # Reuse one persisted order for every transition.
    assert created.json()["status"] == "pending" and client.get("/api/auth/me", headers=ch).json()["wallet_balance_vnd"] == "10000000.00"  # Creation alone does not spend money.
    assert client.get("/api/orders", headers=ch).json()["total"] == 1  # List customer-owned records.
    assert client.get(f"/api/orders/{order_id}", headers=ch).json()["items"][0]["snapshot_price_vnd"] == "100000.00"  # Inspect saved snapshots.
    paid: Any = client.post(f"/api/orders/{order_id}/confirm-payment", headers=ch)  # Spend only the stored total.
    assert paid.status_code == 200 and paid.json()["wallet_balance_vnd"] == "9870000.00"  # Debit exactly once.
    assert client.post(f"/api/orders/{order_id}/confirm-payment", headers=ch).status_code == 409  # Refuse a repeated debit.
    assert client.get("/api/seller/orders?status=paid&sort_by=amount_desc", headers=sh).json()["total"] == 1  # Read store-scoped orders.
    assert client.patch(f"/api/seller/orders/{order_id}/status", headers=sh, json={"status": "paid"}).status_code == 422  # Sellers cannot debit customer wallets.
    assert client.patch(f"/api/seller/orders/{order_id}/status", headers=sh, json={"status": "delivered"}).status_code == 409  # Reject skipped fulfillment.
    for status in ("shipped", "delivered"):  # Fulfill strictly in sequence.
        assert client.patch(f"/api/seller/orders/{order_id}/status", headers=sh, json={"status": status}).status_code == 200  # Record server delivery time.
    complaint: Any = client.post("/api/complaints", headers=ch, json={"order_id": order_id, "type": "refund", "description": "Damaged item"})  # Submit directly without a model.
    assert complaint.status_code == 201 and complaint.json()["amount_vnd"] == "130000.00"  # Use the full saved total.
    complaint_id: int = complaint.json()["complaint_id"]  # Reuse the persisted complaint.
    assert client.get("/api/complaints?type=refund&status=pending", headers=ch).json()["total"] == 1  # Filter customer requests.
    assert client.get(f"/api/complaints/{complaint_id}", headers=ch).json()["refund_transaction"] is None  # Inspect the pending subtype.
    assert client.get("/api/seller/complaints?sort_by=id_desc", headers=sh).json()["total"] == 1  # Read store complaints separately.
    approved: Any = client.patch(f"/api/seller/complaints/{complaint_id}/review", headers=sh, json={"decision": "approved"})  # Record and credit atomically.
    assert approved.status_code == 200 and approved.json()["wallet_balance_vnd"] == "10000000.00"  # Complete the wallet round trip.
    assert approved.json()["refund_transaction"]["amount_vnd"] == "130000.00"  # Record exactly what was credited.
    assert client.get("/api/seller/refunds?status=approved&sort_by=amount_asc", headers=sh).json()["total"] == 1  # Use the dedicated refund endpoint.
    assert client.get(f"/api/orders/{order_id}", headers=ch).json()["status"] == "delivered_complaint"  # Preserve permanent complaint history.
    pending: Any = client.post("/api/orders", headers=ch, json={**SHIPPING, "items": [{"item_id": item_id, "quantity": 1}]}).json()  # Create an independent cancellation example.
    canceled: Any = client.patch(f"/api/orders/{pending['order_id']}/cancel", headers=ch)  # Restore the unpaid reservation.
    assert canceled.status_code == 200 and canceled.json()["wallet_balance_vnd"] == "10000000.00"  # Do not credit an unpaid order.
    assert client.delete(f"/api/seller/items/{item_id}", headers=sh).status_code == 409  # Preserve historical foreign keys.
    unused: Any = client.post("/api/seller/items", headers=sh, json={"name": "Unknown prefix", "current_price_vnd": 1, "stock_quantity": 0}).json()  # Allow unclassified inventory.
    assert unused["gender"] is None and unused["cat"] is None  # Never invent classifications.
    assert client.delete(f"/api/seller/items/{unused['item_id']}", headers=sh).status_code == 204  # Delete an unreferenced owned item.
    assert client.delete(f"/api/customer/addresses/{address_id}", headers=ch).status_code == 204  # Preserve historical shipping snapshots.
    assert client.post("/api/auth/logout", headers=ch).status_code == 204  # Confirm credential disposal without revocation.
    with connect_database() as connection:  # Verify database-level postconditions.
        assert connection.execute("SELECT count(*) AS n FROM public.refund_transaction").fetchone()["n"] == 1  # Prove one actual refund record.


@pytest.mark.parametrize("paid", [False, True])  # Verify both cancellation money rules.
def test_cancellation_returns_only_paid_money(client: Any, accounts: dict[str, Any], paid: bool) -> None:  # Restore stock once and wallet payment once.
    item: dict[str, Any] = seed_item(accounts)  # Start with ten units.
    order: dict[str, Any] = reserve(accounts, item["item_id"])  # Reserve one unit.
    if paid:  # Spend before cancellation only in the paid case.
        orders.pay_order(accounts["customer"], order["order_id"])  # Debit the stored total.
    result: dict[str, Any] = orders.cancel_order(accounts["customer"], order["order_id"])  # Execute the shared cancellation transaction.
    assert result["wallet_balance_vnd"] == Decimal("10000000.00")  # Always end at the initial balance.
    assert catalog.item(item["item_id"])["stock_quantity"] == 10  # Restore inventory once.
    assert race(lambda: orders.cancel_order(accounts["customer"], order["order_id"])) == 409  # Never repeat restoration or credit.


def test_simultaneous_payments_share_one_wallet(accounts: dict[str, Any]) -> None:  # Prevent spending the same balance on two orders.
    item: dict[str, Any] = seed_item(accounts)  # Provide enough stock for both reservations.
    pending: list[dict[str, Any]] = [reserve(accounts, item["item_id"]) for _ in range(2)]  # Create separate competing orders.
    with connect_database() as connection:  # Give this synthetic customer funds for exactly one order.
        connection.execute("UPDATE public.customer SET wallet_balance_vnd=130000 WHERE customer_id=%s", (accounts["customer"].account_id,))  # Never mutate the ordinary local or cloud database.
    with ThreadPoolExecutor(max_workers=2) as pool:  # Use independent real sessions.
        results: list[Any] = list(pool.map(lambda record: race(lambda: orders.pay_order(accounts["customer"], record["order_id"])), pending))  # Compete for one wallet lock.
    assert sum(isinstance(result, dict) for result in results) == 1 and 409 in results  # Debit only one order.
    with connect_database() as connection:  # Inspect committed money.
        assert connection.execute("SELECT wallet_balance_vnd FROM public.customer WHERE customer_id=%s", (accounts["customer"].account_id,)).fetchone()["wallet_balance_vnd"] == 0  # Never go negative.


def test_payment_cancellation_race(accounts: dict[str, Any]) -> None:  # Serialize different actions against the same order.
    item: dict[str, Any] = seed_item(accounts)  # Start with ten units.
    order: dict[str, Any] = reserve(accounts, item["item_id"])  # Reserve one unit.
    with ThreadPoolExecutor(max_workers=2) as pool:  # Execute payment and cancellation concurrently.
        results: list[Any] = list(pool.map(race, [lambda: orders.pay_order(accounts["customer"], order["order_id"]), lambda: orders.cancel_order(accounts["customer"], order["order_id"])]))  # Race the shared order lock.
    assert any(isinstance(result, dict) and result["status"] == "canceled" for result in results)  # Cancellation must finish successfully.
    with connect_database() as connection:  # Verify the combined invariant regardless of which action won first.
        assert connection.execute("SELECT wallet_balance_vnd FROM public.customer WHERE customer_id=%s", (accounts["customer"].account_id,)).fetchone()["wallet_balance_vnd"] == Decimal("10000000.00")  # Never lose or duplicate money.
    assert catalog.item(item["item_id"])["stock_quantity"] == 10  # Restore stock exactly once.


def test_stock_contention_and_price_snapshot(accounts: dict[str, Any]) -> None:  # Prevent overselling and price rewriting.
    item: dict[str, Any] = seed_item(accounts, stock=1)  # Supply one unit for two requests.
    with ThreadPoolExecutor(max_workers=2) as pool:  # Race independent stock reservations.
        results: list[Any] = list(pool.map(lambda _: race(lambda: reserve(accounts, item["item_id"])), range(2)))  # Compete for the same item row.
    assert sum(isinstance(result, dict) for result in results) == 1 and 409 in results  # Sell at most one unit.
    order: dict[str, Any] = next(result for result in results if isinstance(result, dict))  # Inspect the winning order.
    catalog.update_item(accounts["seller"], item["item_id"], {"current_price_vnd": Decimal("200000.00")})  # Change future catalog prices.
    assert orders.get_order(accounts["customer"], order["order_id"])["items"][0]["snapshot_price_vnd"] == Decimal("100000.00")  # Preserve what this customer agreed to pay.


@pytest.mark.parametrize("operation", ["payment", "cancellation", "refund"])  # Inject failures after preceding writes.
def test_financial_write_failure_rolls_back(client: Any, accounts: dict[str, Any], operation: str) -> None:  # Exercise real database rollback.
    item: dict[str, Any] = seed_item(accounts)  # Provide canonical order line references.
    order: dict[str, Any] = reserve(accounts, item["item_id"])  # Begin with a pending order and nine units.
    if operation != "payment":  # Prepare a paid cancellation or delivered refund.
        orders.pay_order(accounts["customer"], order["order_id"])  # Save the initial debit.
    if operation == "refund":  # Prepare a real delivered complaint.
        orders.advance_order(accounts["seller"], order["order_id"], "shipped")  # Fulfill sequentially.
        orders.advance_order(accounts["seller"], order["order_id"], "delivered")  # Set delivered_at.
        complaint: dict[str, Any] = complaints.submit_complaint(accounts["customer"], order_id=order["order_id"], type="refund", description="Damaged")  # Record a full-order refund request.
    with connect_database() as connection:  # Install a disposable failure trigger.
        table: str = "customer" if operation == "refund" else '"order"'  # Fail refund after its transaction insert, or payment/cancellation after money changes.
        connection.execute(f"CREATE FUNCTION fail_operation() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'injected failure'; END $$; CREATE TRIGGER fail_operation BEFORE UPDATE ON public.{table} FOR EACH ROW EXECUTE FUNCTION fail_operation()")  # Keep this trigger inside the guarded test database.
    ch: dict[str, str] = headers("customer@example.com")  # Use real customer authentication.
    if operation == "refund":  # Exercise the canonical review route.
        response: Any = client.patch(f"/api/seller/complaints/{complaint['complaint_id']}/review", headers=headers("seller@example.com"), json={"decision": "approved"})  # Fail wallet credit after inserting the refund record.
    elif operation == "payment":  # Exercise payment rollback.
        response = client.post(f"/api/orders/{order['order_id']}/confirm-payment", headers=ch)  # Fail status update after the wallet debit.
    else:  # Exercise cancellation rollback.
        response = client.patch(f"/api/orders/{order['order_id']}/cancel", headers=ch)  # Fail status update after wallet and stock restoration.
    assert response.status_code == 503 and "injected" not in response.text  # Sanitize database failures.
    with connect_database() as connection:  # Check every committed postcondition.
        balance: Decimal = connection.execute("SELECT wallet_balance_vnd FROM public.customer WHERE customer_id=%s", (accounts["customer"].account_id,)).fetchone()["wallet_balance_vnd"]  # Inspect the wallet after rollback.
        assert balance == Decimal("10000000.00" if operation == "payment" else "9870000.00")  # Undo every partial money change.
        assert connection.execute("SELECT count(*) AS n FROM public.refund_transaction").fetchone()["n"] == 0  # Undo the refund insert too.
        if operation == "refund":  # Verify complaint status did not finalize.
            assert connection.execute("SELECT status FROM public.complaint WHERE complaint_id=%s", (complaint["complaint_id"],)).fetchone()["status"] == "pending"  # Keep the request recoverable.
    assert catalog.item(item["item_id"])["stock_quantity"] == 9  # Roll back any partial inventory restoration.


def test_ownership_strict_inputs_and_defaults(client: Any, accounts: dict[str, Any]) -> None:  # Test two customers and two stores across read/write endpoints.
    ch, other, sh, outsider = (headers(email) for email in ("customer@example.com", "other@example.com", "seller@example.com", "outsider@example.com"))  # Use separate verified identities.
    item: dict[str, Any] = seed_item(accounts)  # Create store-owned inventory.
    order: dict[str, Any] = reserve(accounts, item["item_id"])  # Create a customer-owned order.
    assert client.get(f"/api/orders/{order['order_id']}", headers=other).status_code == 404  # Hide another customer's order.
    assert client.post(f"/api/orders/{order['order_id']}/confirm-payment", headers=other).status_code == 404  # Protect payment too.
    assert client.get("/api/orders", headers=sh).status_code == 403  # Enforce role separation.
    assert client.get("/api/seller/orders", headers=outsider).json()["total"] == 0  # Scope seller lists in SQL.
    assert client.patch(f"/api/seller/items/{item['item_id']}", headers=outsider, json={"name": "Stolen"}).status_code == 404  # Hide foreign inventory.
    assert client.delete(f"/api/seller/items/{item['item_id']}", headers=outsider).status_code == 404  # Protect deletion.
    assert client.post("/api/orders", headers=ch, json={**SHIPPING, "customer_id": 99, "items": [{"item_id": item["item_id"], "quantity": 1}]}).status_code == 422  # Reject identity injection.
    assert client.post("/api/seller/items", headers=sh, json={"name": "Item", "current_price_vnd": "1", "stock_quantity": 1, "store_id": 999}).status_code == 422  # Reject store override.
    assert client.post("/api/auth/customer/register", json={"name": "Override", "email": "override@example.com", "password": PASSWORD, "wallet_balance_vnd": "99999999"}).status_code == 422  # Keep starting funds server-owned.
    assert client.post("/api/auth/customer/login", json={"email": "seller@example.com", "password": "synthetic-test-password"}).status_code == 403  # Check the portal only after valid credentials.
    assert client.post("/api/auth/customer/login", json={"email": "seller@example.com", "password": "wrong-password"}).status_code == 401  # Avoid leaking a role before password verification.
    saved: Any = client.post("/api/customer/addresses", headers=ch, json=ADDRESS).json()  # Create the first default.
    assert client.post("/api/customer/addresses", headers=ch, json=ADDRESS).status_code == 409  # Refuse a second default.
    assert client.delete(f"/api/customer/addresses/{saved['address_id']}", headers=other).status_code == 404  # Protect address deletion.
    assert client.put(f"/api/customer/addresses/{saved['address_id']}", headers=other, json=ADDRESS).status_code == 404  # Protect replacement.
    assert client.patch(f"/api/customer/addresses/{saved['address_id']}/default", headers=other, json={"is_default": False}).status_code == 404  # Protect default toggles.
    for path in ("/api/items?cat=unknown", "/api/items?gender=unknown", "/api/items?min_price_vnd=2&max_price_vnd=1", "/api/items?page_size=101"):
        assert client.get(path).status_code == 422  # Reject invalid public filters.


@pytest.mark.parametrize("kind,decision", [("delivery", "approved"), ("others", "approved"), ("refund", "rejected")])  # Review non-financial outcomes without crediting money.
def test_nonfinancial_reviews_preserve_wallet(client: Any, accounts: dict[str, Any], kind: str, decision: str) -> None:  # Keep the complaint order state permanent.
    response: Any = client.post("/api/complaints", headers=headers("customer@example.com"), json={"order_id": accounts["order_id"], "type": kind, "description": "Test complaint", "new_delivery_address": "New test address" if kind == "delivery" else None})  # Use the canonical subtype request.
    assert response.status_code == 201  # Require the subtype and order transition to commit together.
    complaint_id: int = response.json()["complaint_id"]  # Reuse the real record.
    reviewed: Any = client.patch(f"/api/seller/complaints/{complaint_id}/review", headers=headers("seller@example.com"), json={"decision": decision})  # Finalize the request directly.
    assert reviewed.status_code == 200 and reviewed.json()["refund_transaction"] is None and reviewed.json()["wallet_balance_vnd"] is None  # Create no financial side effects.
    assert client.get("/api/auth/me", headers=headers("customer@example.com")).json()["wallet_balance_vnd"] == "10000000.00"  # Preserve the initial wallet balance.
    assert client.get(f"/api/orders/{accounts['order_id']}", headers=headers("customer@example.com")).json()["status"] == "delivered_complaint"  # Never reopen complaint eligibility.
    repeated: Any = client.patch(f"/api/seller/complaints/{complaint_id}/review", headers=headers("seller@example.com"), json={"decision": decision})  # Repeat the same nonfinancial decision.
    assert repeated.status_code == (409 if kind == "refund" else 200)  # Only refund reviews require pending status.


def test_new_and_legacy_approval_race(client: Any, accounts: dict[str, Any]) -> None:  # Prove both interfaces share the same lock and unique record.
    pending: dict[str, Any] = complaints.submit_complaint(accounts["customer"], order_id=accounts["order_id"], type="refund", description="Damaged")  # Create one real pending refund.
    from traditional_services.refunds import approve_customer_refund_complaint  # Exercise the compatibility adapter too.
    with ThreadPoolExecutor(max_workers=2) as pool:  # Use independent database sessions.
        operations: list[Callable[[], Any]] = [lambda: complaints.review_complaint(accounts["seller"], complaint_id=pending["complaint_id"], decision="approved"), lambda: approve_customer_refund_complaint(account_id=accounts["seller"].account_id, role="seller", complaint_id=pending["complaint_id"])]  # Race canonical and legacy services.
        results: list[Any] = list(pool.map(race, operations))  # Capture expected conflicts only.
    assert sum(isinstance(result, dict) for result in results) == 1 and 409 in results  # One approval wins.
    with connect_database() as connection:  # Verify actual committed postconditions.
        assert connection.execute("SELECT count(*) AS n FROM public.refund_transaction").fetchone()["n"] == 1  # Record one transaction.
        assert connection.execute("SELECT wallet_balance_vnd FROM public.customer WHERE customer_id=%s", (accounts["customer"].account_id,)).fetchone()["wallet_balance_vnd"] == Decimal("10000123.45")  # Credit once across both interfaces.


def test_order_creation_failure_and_mixed_store_rollback(client: Any, accounts: dict[str, Any]) -> None:  # Keep inventory consistent when checkout cannot complete.
    item: dict[str, Any] = seed_item(accounts)  # Create ten units in the owning store.
    foreign: dict[str, Any] = catalog.create_item(accounts["outsider"], {"name": "Other item", "current_price_vnd": Decimal("1.00"), "stock_quantity": 1, "image_url": None})  # Create a second store's item.
    mixed: Any = client.post("/api/orders", headers=headers("customer@example.com"), json={**SHIPPING, "items": [{"item_id": item["item_id"], "quantity": 1}, {"item_id": foreign["item_id"], "quantity": 1}]})  # Try a multi-store order.
    assert mixed.status_code == 409 and mixed.json()["detail"]["code"] == "mixed_store_items"  # Enforce single-store ownership.
    with connect_database() as connection:  # Fail after creating the base order but before finishing line insertion.
        connection.execute("CREATE FUNCTION fail_line() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'injected failure'; END $$; CREATE TRIGGER fail_line BEFORE INSERT ON public.order_item_pair FOR EACH ROW EXECUTE FUNCTION fail_line()")  # Keep the trigger disposable.
    failed: Any = client.post("/api/orders", headers=headers("customer@example.com"), json={**SHIPPING, "items": [{"item_id": item["item_id"], "quantity": 1}]})  # Exercise the actual transaction.
    assert failed.status_code == 503 and catalog.item(item["item_id"])["stock_quantity"] == 10  # Restore all partial reservations.
    with connect_database() as connection:  # Verify the failed base order did not persist.
        assert connection.execute("SELECT count(*) AS n FROM public.\"order\" WHERE status='pending'").fetchone()["n"] == 0  # Leave no orphan pending order.


@pytest.mark.parametrize("role,table", [("customer", "customer"), ("seller", "store")])  # Fail each aggregate after inserting its account.
def test_portal_registration_rollback(client: Any, role: str, table: str) -> None:  # Keep new registration atomic for both roles.
    with connect_database() as connection:  # Install a disposable subtype failure.
        connection.execute(f"CREATE FUNCTION fail_registration() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'injected failure'; END $$; CREATE TRIGGER fail_registration BEFORE INSERT ON public.{table} FOR EACH ROW EXECUTE FUNCTION fail_registration()")  # Never use this fixture outside the isolated runner.
    body: dict[str, Any] = {"name": "Test", "email": "rollback-new@example.com", "password": PASSWORD}  # Use a minimal account body.
    if role == "seller":  # Provide the required store name.
        body["store_name"] = "Rollback store"  # Fail only at the intended database boundary.
    assert client.post(f"/api/auth/{role}/register", json=body).status_code == 503  # Return a sanitized service error.
    with connect_database() as connection:  # Inspect committed aggregate records.
        assert connection.execute("SELECT count(*) AS n FROM public.account").fetchone()["n"] == 0  # Roll back the earlier account insert.


def test_role_rechecked_inside_write_transaction(accounts: dict[str, Any]) -> None:  # Simulate a role change after token dependency verification.
    item: dict[str, Any] = seed_item(accounts)  # Create a real item before changing the actor's current role.
    with connect_database() as connection:  # Modify only the disposable synthetic account.
        connection.execute("UPDATE public.account SET role='seller' WHERE account_id=%s", (accounts["customer"].account_id,))  # Leave the previously verified Account object stale.
    assert race(lambda: reserve(accounts, item["item_id"])) == 403  # Deny the stale role inside the transaction.

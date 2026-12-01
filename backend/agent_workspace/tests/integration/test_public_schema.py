"""Exercise canonical seed/reset SQL and reader access after public-schema updates."""  # Use only the guarded disposable test database.

import hashlib  # Sign a short-lived test identity.
import hmac  # Match the production reader-identity contract.
import os  # Read only the test runner's generated key.
from pathlib import Path  # Load canonical SQL without competing schema copies.
import time  # Expire test reader identities promptly.
from typing import Any  # Type real database rows and account fixtures.
import pytest  # Mark actual PostgreSQL integration checks.
from traditional_database.connection import connect_database  # Use the existing disposable-database fixture boundary.
from traditional_services.refunds import approve_customer_refund_complaint, request_customer_refund  # Exercise unchanged production operations.

pytestmark = pytest.mark.integration  # Require the explicitly guarded test runner.
SQL_ROOT: Path = Path(__file__).resolve().parents[4] / "script/postgresql_initialization"  # Keep script files authoritative.


def test_canonical_seed_refund_and_reset(database: None) -> None:  # Catch seed constraints, identity collisions, and broken DROP syntax.
    public: Path = SQL_ROOT / "create_schema_and_data/create_public_schema"  # Locate the synchronized SQL folder.
    with connect_database() as connection:  # Load only this test's empty business tables.
        connection.execute((public / "insert_synthetic_data.sql").read_text(encoding="utf-8"))  # Include the canonical controlled complaints.
    with connect_database() as connection:  # Inspect the committed seed before making a demonstration refund.
        order: Any = connection.execute('SELECT o.order_id, o.customer_id, o.store_id, s.seller_id, o.total_amount_vnd, c.wallet_balance_vnd FROM public."order" o JOIN public.seller s USING (store_id) JOIN public.customer c USING (customer_id) WHERE o.status=\'delivered\' AND NOT EXISTS (SELECT 1 FROM public.complaint c WHERE c.order_id=o.order_id AND c.type=\'refund\' AND c.status IN (\'pending\',\'approved\')) ORDER BY o.order_id LIMIT 1').fetchone()  # Reuse the setup helper's actual ownership rule.
        assert (order["customer_id"], order["seller_id"], order["store_id"], order["order_id"]) == (26, 205, 5, 2)  # Keep guide examples tied to this canonical seed.
        assert connection.execute('SELECT count(*) AS total FROM public."order"').fetchone()["total"] == 50  # Verify the replacement seed, rather than the previous larger seed.
        next_id: int = connection.execute("SELECT nextval(pg_get_serial_sequence('account', 'account_id')) AS value").fetchone()["value"]  # Test explicit-ID sequence repair.
        assert next_id > connection.execute("SELECT max(account_id) AS value FROM public.account").fetchone()["value"]  # New signup cannot collide with seed accounts.
    refund: dict[str, Any] = request_customer_refund(account_id=order["customer_id"], role="customer", order_id=order["order_id"], description="Synthetic damaged item")  # Run the normal customer operation against new seed data.
    approved: dict[str, Any] = approve_customer_refund_complaint(account_id=order["seller_id"], role="seller", complaint_id=refund["complaint_id"])  # Resolve seller ownership through the store.
    assert approved["wallet_balance_vnd"] == order["wallet_balance_vnd"] + order["total_amount_vnd"]  # Preserve the full-order refund contract.
    with connect_database() as connection:  # Test deletion only inside this disposable database.
        connection.execute((public / "delete_tables.sql").read_text(encoding="utf-8"))  # Execute the repaired full table list.
        assert connection.execute("SELECT to_regclass('public.customer_address') AS value").fetchone()["value"] is None  # Remove the newly added dependent table too.
        connection.execute((public / "create_tables.sql").read_text(encoding="utf-8"))  # Prove all old tables and enum types were removed.


def test_new_columns_and_saved_address_isolation(accounts: dict[str, Any]) -> None:  # Prevent column-permission failures and cross-customer address reads.
    with connect_database() as connection:  # Install the real security scripts in this disposable database.
        connection.execute("DROP SCHEMA IF EXISTS app_auth CASCADE; DROP SCHEMA IF EXISTS app_private CASCADE")  # Remove only prior test identity infrastructure.
        grants: str = (SQL_ROOT / "enforce_security/001_create_reader_roles_and_grants.sql").read_text(encoding="utf-8")  # Reuse canonical column grants.
        existing: set[str] = {row["rolname"] for row in connection.execute("SELECT rolname FROM pg_roles WHERE rolname IN ('agent_customer_reader', 'agent_seller_reader')").fetchall()}  # Preserve shared local reader-role passwords.
        grants = "\n".join(line for line in grants.splitlines() if not (line.startswith("CREATE ROLE ") and line.split()[2] in existing))  # Create roles only when the isolated cluster lacks them.
        connection.execute(grants)  # Apply current grants without rotating existing roles.
        for name in ("002_create_identity_auth_infrastructure.sql", "003_create_verified_account_identity_function.sql", "004_enable_row_level_security_policies.sql"):  # Keep identity and policies in dependency order.
            connection.execute((SQL_ROOT / "enforce_security" / name).read_text(encoding="utf-8"))  # Use actual signed-identity and row policies.
        connection.execute("UPDATE app_private.identity_secret SET secret=%s WHERE id=1", (os.environ["APP_RLS_SIGNING_KEY"],))  # Use the runner's ephemeral key.
        for account in (accounts["customer"], accounts["other"]):  # Create two independent private address books.
            connection.execute("INSERT INTO public.customer_address (customer_id, label, receiver_name, phone, province_name, ward_name, street) VALUES (%s, 'Home', 'Test receiver', '0901234567', 'Test province', 'Test ward', 'Test street')", (account.account_id,))  # Satisfy the canonical address constraints.
    for role, account in (("agent_customer_reader", accounts["customer"]), ("agent_seller_reader", accounts["seller"])):  # Exercise both actual reader identities.
        expiry: int = int(time.time()) + 60  # Keep signed test claims short-lived.
        signature: str = hmac.new(os.environ["APP_RLS_SIGNING_KEY"].encode(), f"{account.account_id}:{expiry}:{role}".encode(), hashlib.sha256).hexdigest()  # Bind the signature to the real session user.
        with connect_database() as connection:  # Session authorization changes remain local to this transaction.
            connection.execute(f"SET LOCAL SESSION AUTHORIZATION {role}")  # Use only the two fixed role names above.
            connection.execute("SELECT set_config('app.account_id', %s, true), set_config('app.expires_at', %s, true), set_config('app.signature', %s, true)", (str(account.account_id), str(expiry), signature))  # Supply the production identity claims.
            rows: list[Any] = connection.execute('SELECT receiver_name, receiver_phone, delivered_at FROM public."order"').fetchall()  # Verify new order columns are readable under existing ownership rules.
            assert len(rows) == 1  # Both readers can see the shared owned order.
            connection.execute("SELECT image_url FROM public.item").fetchall()  # Check the new item column grant, even with no items.
            if role == "agent_customer_reader":  # Only customers receive saved-address access.
                addresses: list[Any] = connection.execute("SELECT customer_id FROM public.customer_address").fetchall()  # Apply the new row policy.
                assert [row["customer_id"] for row in addresses] == [account.account_id]  # Hide the other customer's address.
            else:  # Sellers receive delivery details through their orders only.
                assert not connection.execute("SELECT has_column_privilege(current_user, 'public.customer_address', 'street', 'SELECT') AS allowed").fetchone()["allowed"]  # Do not expose a customer's saved-address book.


@pytest.mark.skipif(os.environ.get("PROJECT_A_SERVER_DRIVER") != "langhost", reason="Requires the LangHost runner's separate disposable conversation database.")  # Keep the optional official-server runner supported.
def test_local_setup_rejects_retained_old_schema(database: None, monkeypatch: pytest.MonkeyPatch) -> None:  # Preserve ordinary development data during file-only upgrades.
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "helpers"))  # Import only the workspace-owned setup helper.
    import local_deployment  # Keep external operations under this test's explicit database boundary.
    from urllib.parse import urlparse  # Read the disposable conversation database name.
    monkeypatch.setattr(local_deployment, "local_environment", lambda path: dict(os.environ))  # The database fixture already verifies this test's loopback target.
    monkeypatch.setattr(local_deployment, "LOCAL_BUSINESS", os.environ["PROJECT_A_DISPOSABLE_DB"])  # Never inspect the ordinary local business database.
    monkeypatch.setattr(local_deployment, "LOCAL_CONVERSATIONS", urlparse(os.environ["DATABASE_URI"]).path.lstrip("/"))  # Keep maintenance checks inside this run's generated databases.
    with connect_database() as connection:  # Simulate a successfully initialized database from the older schema.
        connection.execute("DROP TABLE public.customer_address; CREATE TABLE public.local_setup_marker (version integer NOT NULL); INSERT INTO public.local_setup_marker VALUES (1)")  # Remove one required new table without altering external data.
    with pytest.raises(RuntimeError, match="older public schema"):  # Require a clear explicit-reset instruction.
        local_deployment.seed()  # Refuse automatic migration or destructive reseeding.
    with connect_database() as connection:  # Confirm the refusal did not reset anything.
        assert connection.execute("SELECT version FROM public.local_setup_marker").fetchone()["version"] == 1  # Retain the original marker and database.

"""Verify explicit seed credential preparation using disposable PostgreSQL only."""  # Never select Supabase in regression tests.

from pathlib import Path  # Import the workspace helper without moving it into application startup.
from typing import Any  # Type synthetic fixtures and database results.
import pytest  # Mark tests that require the guarded local database.
from pwdlib import PasswordHash  # Verify actual Argon2 hashes.
from psycopg.errors import RaiseException  # Match the deliberately injected PostgreSQL failure.
from traditional_database.connection import connect_database  # Reuse the test database guard.

pytestmark = pytest.mark.integration  # Require the disposable Docker test runner.


def seed_identifiers(accounts: dict[str, Any]) -> list[tuple[int, str, str]]:  # Simulate canonical placeholders on the existing synthetic fixture.
    rows: list[tuple[int, str, str]] = []  # Keep synthetic identifiers separate from business data.
    with connect_database() as connection:  # Update only this test's owning customer and seller.
        for role in ("customer", "seller"):  # Exercise both login portals.
            identity: int = accounts[role].account_id  # Use database-generated fixture identities.
            email: str = f"{role}{identity}@market-demo.local"  # Match the canonical naming convention.
            connection.execute("UPDATE public.account SET email = %s, password_hash = %s WHERE account_id = %s", (email, f"default_{identity}", identity))  # Use public synthetic seed placeholders only.
            rows.append((identity, email, role))  # Retain the exact records expected to change.
    return rows  # Never return private environment credentials.


def test_prepare_all_seed_logins_preserves_business_data(client: Any, accounts: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:  # Upgrade both roles and leave real registrations unchanged.
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "helpers"))  # Import only the checked-in helper.
    from synthetic_logins import prepare_synthetic_logins  # Import a function that never loads environment files.
    identities: list[tuple[int, str, str]] = seed_identifiers(accounts)  # Simulate an existing unprepared canonical seed.
    with connect_database() as connection:  # Snapshot the fixture's business data before preparation.
        before: Any = connection.execute('SELECT (SELECT jsonb_agg(c ORDER BY customer_id) FROM public.customer c) AS customers, (SELECT jsonb_agg(o ORDER BY order_id) FROM public."order" o) AS orders').fetchone()  # Include wallets and full order records.
        untouched: str = connection.execute("SELECT password_hash FROM public.account WHERE account_id = %s", (accounts["other"].account_id,)).fetchone()["password_hash"]  # Protect an ordinary valid registration.
        inspection: dict[str, int] = prepare_synthetic_logins(connection)  # Default to inspection without writes.
        assert inspection["placeholders"] == 2 and inspection["upgraded"] == 0  # Do not silently prepare credentials.
        report: dict[str, int] = prepare_synthetic_logins(connection, apply=True)  # Explicitly prepare both canonical accounts.
        assert report["upgraded"] == 2 and report["unrecognized"] == 0  # Require complete conversion of known placeholders.
        hashes: dict[int, str] = {}  # Retain only this test's synthetic hashes for idempotence checks.
        for identity, email, role in identities:  # Verify each role's exact credential.
            stored: str = connection.execute("SELECT password_hash FROM public.account WHERE account_id = %s", (identity,)).fetchone()["password_hash"]  # Read the prepared synthetic hash.
            assert PasswordHash.recommended().verify(f"default_{identity}", stored)  # Require real Argon2 verification.
            hashes[identity] = stored  # Ensure an ordinary rerun preserves the existing hash.
        assert prepare_synthetic_logins(connection, apply=True)["upgraded"] == 0  # Do not rotate prepared credentials.
        for identity, stored in hashes.items():  # Check hash stability explicitly.
            assert connection.execute("SELECT password_hash FROM public.account WHERE account_id = %s", (identity,)).fetchone()["password_hash"] == stored  # Preserve existing prepared credentials.
        assert connection.execute("SELECT password_hash FROM public.account WHERE account_id = %s", (accounts["other"].account_id,)).fetchone()["password_hash"] == untouched  # Exclude real registrations.
        after: Any = connection.execute('SELECT (SELECT jsonb_agg(c ORDER BY customer_id) FROM public.customer c) AS customers, (SELECT jsonb_agg(o ORDER BY order_id) FROM public."order" o) AS orders').fetchone()  # Compare complete business records.
        assert after == before  # Credential preparation cannot alter wallets or orders.
    for identity, email, role in identities:  # Verify each prepared identity through the actual HTTP boundary.
        response: Any = client.post(f"/api/auth/{role}/login", json={"email": email, "password": f"default_{identity}"})  # Do not call models or reset the database.
        assert response.status_code == 200 and response.json()["account"]["account_id"] == identity  # Return the original account.


def test_preparation_preserves_unrecognized_credentials(accounts: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:  # Do not guess or reset custom passwords.
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "helpers"))  # Import the workspace helper only.
    from synthetic_logins import prepare_synthetic_logins  # Keep preparation explicit.
    identities: list[tuple[int, str, str]] = seed_identifiers(accounts)  # Create two canonical fixture identifiers.
    with connect_database() as connection:  # Replace one test placeholder with an unrecognized credential.
        connection.execute("UPDATE public.account SET password_hash = %s WHERE account_id = %s", ("unrecognized-test-placeholder", identities[0][0]))  # Never use real credentials in fixtures.
        report: dict[str, int] = prepare_synthetic_logins(connection, apply=True)  # Upgrade only the exact remaining seed placeholder.
        assert report["upgraded"] == 1 and report["unrecognized"] == 1  # Report a gap instead of guessing a password.
        assert connection.execute("SELECT password_hash FROM public.account WHERE account_id = %s", (identities[0][0],)).fetchone()["password_hash"] == "unrecognized-test-placeholder"  # Preserve custom credentials.


def test_seed_preparation_rolls_back_the_batch(accounts: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:  # Avoid leaving half a credential batch prepared after a failure.
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "helpers"))  # Import the same helper used by local setup.
    from synthetic_logins import prepare_synthetic_logins  # Avoid copying preparation logic.
    identities: list[tuple[int, str, str]] = seed_identifiers(accounts)  # Order the customer before the seller.
    with connect_database() as connection:  # Inject a failure on the second credential update.
        connection.execute("CREATE FUNCTION fail_seed_hash() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.role = 'seller' THEN RAISE EXCEPTION 'injected failure'; END IF; RETURN NEW; END $$; CREATE TRIGGER fail_seed_hash BEFORE UPDATE OF password_hash ON public.account FOR EACH ROW EXECUTE FUNCTION fail_seed_hash()")  # Restrict the injected failure to this disposable database.
    with pytest.raises(RaiseException, match="injected failure"):  # Require the entire batch transaction to fail.
        with connect_database() as connection:  # Keep the actual production transaction behavior.
            prepare_synthetic_logins(connection, apply=True)  # The customer's earlier update must also roll back.
    with connect_database() as connection:  # Inspect committed state after rollback.
        for identity, email, role in identities:  # Check both affected rows.
            assert connection.execute("SELECT password_hash FROM public.account WHERE account_id = %s", (identity,)).fetchone()["password_hash"] == f"default_{identity}"  # No partial preparation may remain.

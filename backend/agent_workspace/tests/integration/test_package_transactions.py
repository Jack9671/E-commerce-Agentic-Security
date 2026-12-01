"""Verify independent implementations against the same centralized schema."""  # Mutate generated disposable databases only.
from concurrent.futures import ThreadPoolExecutor  # Compete through distinct team-owned connections.
from importlib import import_module  # Exercise each package without compatibility aliases.
from typing import Any  # Type existing synthetic account fixtures.
import pytest  # Reuse the guarded integration database fixture.
from traditional_database.connection import connect_database  # Inspect committed state independently of either operation.

pytestmark = pytest.mark.integration  # Never infer an ordinary or cloud database.


def test_cross_package_refund_is_credited_once(accounts: dict[str, Any]) -> None:  # Central constraints protect both independent adapters.
    adapters: list[Any] = [import_module("traditional_services.refunds"), import_module("agent_services.refunds")]  # Do not share implementation modules.
    def request(adapter: Any) -> dict[str, Any] | None:  # Submit the same eligible order concurrently.
        try:  # One competing request must be denied under the order lock.
            return adapter.request_customer_refund(account_id=accounts["customer"].account_id, role="customer", order_id=accounts["order_id"], description="Shared-schema regression")  # Derive identity from the fixture.
        except Exception as error:  # Compare each package's own error type through its public contract.
            assert getattr(error, "status_code", None) == 409 and getattr(error, "code", None) == "active_refund"  # Reject duplicate pending complaints.
            return None  # Preserve the winning result only.
    with ThreadPoolExecutor(max_workers=2) as executor:  # Use actual simultaneous transactions.
        results: list[dict[str, Any] | None] = list(executor.map(request, adapters))  # Let PostgreSQL serialize both implementations.
    accepted: list[dict[str, Any]] = [value for value in results if value is not None]  # Require one accepted request.
    assert len(accepted) == 1  # No duplicate complaint may survive.
    complaint_id: int = accepted[0]["complaint_id"]  # Approve the actual committed complaint.
    def approve(adapter: Any) -> bool:  # Race both independent approval adapters.
        try:  # Exactly one may credit the wallet.
            adapter.approve_customer_refund_complaint(account_id=accounts["seller"].account_id, role="seller", complaint_id=complaint_id)  # Use verified seller ownership.
            return True  # Record the committed winner.
        except Exception as error:  # Preserve both owners' safe failure envelopes.
            assert getattr(error, "status_code", None) == 409  # Reject a repeated financial effect.
            return False  # The losing transaction contributes no credit.
    with ThreadPoolExecutor(max_workers=2) as executor:  # Hold independent connection pools under contention.
        assert sum(executor.map(approve, adapters)) == 1  # Require exactly one accepted approval.
    with connect_database() as connection:  # Inspect actual final records.
        assert connection.execute("SELECT count(*) AS total FROM public.refund_transaction WHERE order_id=%s", (accounts["order_id"],)).fetchone()["total"] == 1  # Preserve one authoritative refund transaction.
        assert str(connection.execute("SELECT wallet_balance_vnd FROM public.customer WHERE customer_id=%s", (accounts["customer"].account_id,)).fetchone()["wallet_balance_vnd"]) == "10000123.45"  # Credit the saved amount once.


@pytest.mark.parametrize("package", ["agent_services", "traditional_services"])  # Check complete rollback in both implementations.
def test_each_package_rolls_back_incomplete_request(accounts: dict[str, Any], monkeypatch: pytest.MonkeyPatch, package: str) -> None:  # Do not leave a complaint when response construction fails.
    complaints = import_module(package + ".complaints")  # Patch the actual owning implementation.
    refunds = import_module(package + ".refunds")  # Enter through its public adapter.
    def fail(*arguments: Any, **options: Any) -> None:  # Inject a failure after the transaction's related inserts.
        raise RuntimeError("Injected shared-schema rollback check")  # Keep the failure synthetic.
    monkeypatch.setattr(complaints, "read_complaint", fail)  # Fail before the surrounding transaction commits.
    with pytest.raises(RuntimeError):  # Require the adapter to preserve rollback behavior.
        refunds.request_customer_refund(account_id=accounts["customer"].account_id, role="customer", order_id=accounts["order_id"], description="Rollback regression")  # Exercise the same shared schema.
    with connect_database() as connection:  # Read committed results only.
        assert connection.execute("SELECT count(*) AS total FROM public.complaint").fetchone()["total"] == 0  # Roll back parent and subtype together.
        assert connection.execute('SELECT status FROM public."order" WHERE order_id=%s', (accounts["order_id"],)).fetchone()["status"] == "delivered"  # Restore the original order state.

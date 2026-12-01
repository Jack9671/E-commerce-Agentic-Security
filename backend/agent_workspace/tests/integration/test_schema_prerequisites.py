"""Verify refund uniqueness by its PostgreSQL behavior in disposable databases."""  # Never select cloud profiles.
from importlib import import_module  # Exercise both independently owned checks.
import pytest  # Parameterize valid and unsafe schema variants.
from traditional_database.connection import connect_database  # Use the guarded database fixture.

pytestmark = pytest.mark.integration  # Require an explicitly disposable loopback database.


@pytest.mark.parametrize("package", ["agent_services", "traditional_services"])  # Preserve both package boundaries.
@pytest.mark.parametrize("variant", ["canonical", "renamed", "included", "missing", "nonunique", "partial", "composite", "expression", "deferred", "wrong_table"])  # Exercise actual index semantics.
def test_refund_uniqueness_prerequisites(database: None, package: str, variant: str) -> None:  # Inspect real catalog state rather than mocking the query.
    if variant != "canonical":  # Retain the canonical constraints for its baseline case.
        with connect_database() as connection:  # Modify only the generated test database.
            connection.execute("ALTER TABLE public.refund_transaction DROP CONSTRAINT refund_transaction_order_id_key, DROP CONSTRAINT refund_transaction_complaint_refund_id_key")  # Remove both original names.
            for column in ("order_id", "complaint_refund_id"):  # Require independent uniqueness for each link.
                name: str = "deployment_" + column  # Keep alternate names unrelated to canonical defaults.
                if variant == "renamed":  # Match the deployed Supabase constraint behavior.
                    connection.execute(f"ALTER TABLE public.refund_transaction ADD CONSTRAINT {name} UNIQUE ({column})")  # Immediate, complete uniqueness remains valid.
                elif variant == "included":  # Included payload columns do not participate in uniqueness.
                    connection.execute(f"CREATE UNIQUE INDEX {name} ON public.refund_transaction ({column}) INCLUDE (amount_vnd)")  # Accept an equivalent index without a constraint.
                elif variant == "nonunique":  # A name alone cannot establish protection.
                    connection.execute(f"CREATE INDEX refund_transaction_{column}_key ON public.refund_transaction ({column})")  # Use the old canonical name on an unsafe index.
                elif variant == "partial":  # Only some rows would be protected.
                    connection.execute(f"CREATE UNIQUE INDEX {name} ON public.refund_transaction ({column}) WHERE amount_vnd>0")  # Reject incomplete coverage.
                elif variant == "composite":  # A pair can repeat either individual link.
                    connection.execute(f"CREATE UNIQUE INDEX {name} ON public.refund_transaction ({column}, amount_vnd)")  # Reject weaker compound uniqueness.
                elif variant == "expression":  # A transformed value is not the required column guard.
                    connection.execute(f"CREATE UNIQUE INDEX {name} ON public.refund_transaction (({column}::text))")  # Reject expression substitutes.
                elif variant == "deferred":  # Exact-once writes require immediate uniqueness.
                    connection.execute(f"ALTER TABLE public.refund_transaction ADD CONSTRAINT {name} UNIQUE ({column}) DEFERRABLE INITIALLY DEFERRED")  # Reject delayed enforcement.
                elif variant == "wrong_table":  # Names on unrelated tables must not satisfy the check.
                    connection.execute(f"CREATE TABLE public.decoy_{column} ({column} integer UNIQUE)")  # Keep the required refund link unprotected.
    validate = import_module(package + ".prerequisites").validate_business_schema  # Import the actual owning implementation.
    if variant in {"canonical", "renamed", "included"}:  # Equivalent complete safeguards must pass.
        validate()  # Require successful read-only validation.
    else:  # Every weaker schema must fail closed.
        with pytest.raises(ValueError, match=r"refund_transaction\.order_id UNIQUE.*refund_transaction\.complaint_refund_id UNIQUE"):  # Report both missing semantic guards.
            validate()  # Never repair or bypass an unsafe database.

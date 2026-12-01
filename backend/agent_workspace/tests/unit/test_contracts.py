"""Check portable resources and public contracts without a database or providers."""  # Keep default checks fully local.

from importlib import import_module  # Import hyphenated skill modules conventionally.
from importlib.resources import files  # Read installed package assets.
from pathlib import Path  # Compare the packaged schema to its canonical source.
from typing import Any  # Type model validation test payloads.
import pytest  # Parametrize invalid public context and request values.
from pydantic import ValidationError  # Verify fail-closed public schemas.
from agent._internal.schema.trusted_context import AgentRunOptions  # Inspect the deployed public run preferences.
from traditional_api.models import LoginRequest, RefundRequest, SignupRequest  # Exercise form validation independently of services.
from traditional_api.commerce_models import CustomerRegistration  # Keep traditional registration validation strict.


def test_schema_resource_matches_canonical_source() -> None:  # Detect stale deployed schema snapshots.
    root: Path = Path(__file__).resolve().parents[4]  # Locate the checked-in canonical SQL.
    canonical: bytes = (root / "script/postgresql_initialization/create_schema_and_data/create_public_schema/create_tables.sql").read_bytes()  # Preserve verbatim bytes.
    assert files("agent").joinpath("_internal/resources/create_table.sql").read_bytes() == canonical  # Require a verbatim deployment resource.


@pytest.mark.parametrize("role,folder", [("customer", "submit-refund-complaint"), ("seller", "resolve-refund-complaint")])  # Check both installed skill resources.
def test_skill_resources_are_portable(role: str, folder: str) -> None:  # Verify importable tools and packaged instructions.
    module: Any = import_module(f"agent._internal.skills.{role}.{folder}.tools")  # Import the actual string-based tool module.
    assert "CREATE TABLE" in module.files("agent").joinpath("_internal/resources/create_table.sql").read_text()  # Read schema without source-root traversal.
    assert files("agent").joinpath(f"_internal/skills/{role}/{folder}/SKILL.md").is_file()  # Keep dynamic skill discovery functional.


@pytest.mark.parametrize("extra", [{"user_id": 101}, {"role": "seller"}, {"agent_action_budget_middleware_enabled": False}])  # Reject server-owned identity and policy fields.
def test_public_context_rejects_identity(extra: dict[str, Any]) -> None:  # Prevent caller-authored trusted context.
    with pytest.raises(ValidationError):  # Require explicit schema rejection.
        AgentRunOptions.model_validate(extra)  # Validate the deployed public contract.


@pytest.mark.parametrize("value", [0, -1, True, "123"])  # Reject misleading order identifiers.
def test_form_identifier_validation(value: Any) -> None:  # Accept only genuine positive integer IDs.
    with pytest.raises(ValidationError):  # Fail before any database call.
        RefundRequest(order_id=value, description="Damaged")  # Exercise HTTP model validation directly.


def test_blank_description_and_seller_store_validation() -> None:  # Cover form-specific required fields.
    with pytest.raises(ValidationError):  # Refuse descriptions that become empty after trimming.
        RefundRequest(order_id=123, description="   ")  # Use the same minimal refund example.
    with pytest.raises(ValidationError):  # Require a new store for seller registration.
        SignupRequest(name="Seller", email="seller@example.com", password="synthetic-test-password", role="seller")  # Omit the required store name.


@pytest.mark.parametrize("email,expected", [("customer18@market-demo.local", "customer18@market-demo.local"), (" Seller205@MARKET-DEMO.LOCAL ", "seller205@market-demo.local"), ("person@EXAMPLE.COM", "person@example.com")])  # Preserve synthetic login identifiers and ordinary normalization.
def test_login_accepts_existing_seed_email(email: str, expected: str) -> None:  # Validate account lookup identifiers without changing registration.
    request: LoginRequest = LoginRequest(email=email, password="synthetic-test-password")  # Never use real credentials in fixtures.
    assert request.email == expected  # Keep the identifier compatible with case-insensitive account lookup.


@pytest.mark.parametrize("email", ["not-an-email", "bad@@market-demo.local", "customer18@localhost", "person@other.local", "customer0@market-demo.local", "customer18 @market-demo.local"])  # Keep the reserved-domain exception narrow.
def test_login_rejects_invalid_or_unrecognized_reserved_email(email: str) -> None:  # Refuse malformed account identifiers before database access.
    with pytest.raises(ValidationError):  # Return the existing validation failure behavior.
        LoginRequest(email=email, password="synthetic-test-password")  # Exercise the shared login request contract.


def test_registration_still_rejects_seed_email_domain() -> None:  # Permit existing account login without allowing new reserved-domain registrations.
    with pytest.raises(ValidationError):  # Preserve compatibility sign-up validation.
        SignupRequest(name="Synthetic customer", email="customer18@market-demo.local", password="synthetic-test-password", role="customer")  # Keep credentials synthetic.
    with pytest.raises(ValidationError):  # Preserve traditional registration validation too.
        CustomerRegistration(name="Synthetic customer", email="customer18@market-demo.local", password="synthetic-test-password")  # Share no login-only exception with registration.

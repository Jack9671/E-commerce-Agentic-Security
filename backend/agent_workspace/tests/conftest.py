"""Isolate backend tests from local credentials and external providers."""  # Keep all fixtures in the agent workspace.

import os  # Disable local secret-file loading before application imports.
from pathlib import Path  # Read only checked-in synthetic schema definitions.
from collections.abc import Iterator  # Type fixture lifetimes.
from typing import Any  # Type synthetic account fixtures.
import pytest  # Define reusable test fixtures.

os.environ["PYTHON_DOTENV_DISABLED"] = "1"  # Never load the application's local .env during tests.
os.environ["LANGSMITH_TRACING"] = "false"  # Never upload test conversations.
os.environ["DEEPSEEK_API_KEY"] = "test-placeholder"  # Construct clients without real credentials.
os.environ["OPENAI_API_KEY"] = "test-placeholder"  # Prevent accidental provider authentication.
os.environ.pop("LANGSMITH_AGENT_ID", None)  # Remove standalone tracing address conflicts.


@pytest.fixture  # Require an explicitly provisioned loopback database for mutating checks.
def database() -> Iterator[None]:  # Reset only the disposable test database.
    expected: str | None = os.environ.get("PROJECT_A_DISPOSABLE_DB")  # Read the helper's explicit test marker.
    if not expected:  # Keep default unit checks free of database side effects.
        pytest.skip("Run helpers/run_database_checks.py for disposable-database tests.")  # Never infer a database from local settings.
    assert expected.startswith("project_a_test_") and os.environ.get("POSTGRES_DB") == expected  # Refuse any unmarked database.
    assert os.environ.get("POSTGRES_HOST") == "127.0.0.1"  # Restrict test writes to the helper's loopback cluster.
    from traditional_database.connection import close_database_pools, connect_database  # Import only after isolation has been checked.
    from app import close_resources  # Close feature pools before resetting schemas.
    close_resources()  # Release state from any earlier test.
    root: Path = Path(__file__).resolve().parents[3]  # Locate canonical schema sources.
    with connect_database() as connection:  # Reset schemas atomically within this disposable database.
        connection.execute("DROP SCHEMA IF EXISTS agent_data CASCADE; DROP SCHEMA public CASCADE; CREATE SCHEMA public")  # Never run against an external database.
        connection.execute((root / "script/postgresql_initialization/create_schema_and_data/create_public_schema/create_tables.sql").read_text(encoding="utf-8"))  # Use the actual checked-in business schema.
        connection.execute((root / "script/postgresql_initialization/create_schema_and_data/create_agent_data_schema/create_agent_action_budget_tables.sql").read_text(encoding="utf-8"))  # Exercise real quota and lease tables.
    yield  # Execute one test against a fresh schema.
    close_resources()  # Drain jobs before dropping their backing resources.


@pytest.fixture  # Provide a real API client without a network server.
def client(database: None) -> Iterator[Any]:  # Use the same application mounted by Agent Server.
    from fastapi.testclient import TestClient  # Exercise FastAPI request validation and authentication.
    from app import app  # Keep form tests independent of agent construction.
    with TestClient(app) as application_client:  # Run the real startup and shutdown hooks.
        yield application_client  # Expose the authenticated form API to tests.


@pytest.fixture  # Create two customers and two independent stores.
def accounts(database: None) -> dict[str, Any]:  # Keep all user data synthetic.
    from traditional_services.authentication import signup  # Use the actual atomic registration service.
    customer: Any = signup(name="Customer", email="customer@example.com", password="synthetic-test-password", role="customer")  # Create the owning customer.
    other: Any = signup(name="Other", email="other@example.com", password="synthetic-test-password", role="customer")  # Create an unrelated customer.
    seller: Any = signup(name="Seller", email="seller@example.com", password="synthetic-test-password", role="seller", store_name="Test store")  # Create the owning seller and store.
    outsider: Any = signup(name="Outsider", email="outsider@example.com", password="synthetic-test-password", role="seller", store_name="Other store")  # Create an unrelated seller.
    from traditional_database.connection import connect_database  # Seed a minimal order for the shared refund example.
    with connect_database() as connection:  # Insert the order in a committed transaction.
        row: Any = connection.execute('INSERT INTO public."order" (customer_id, store_id, receiver_name, receiver_phone, delivery_address, total_amount_vnd, status) VALUES (%s, %s, \'Test Customer\', \'0901234567\', \'Test delivery address\', 123.45, \'delivered\') RETURNING order_id', (customer.account_id, seller.store_id)).fetchone()  # Supply the canonical schema's required receiver fields.
    return {"customer": customer, "other": other, "seller": seller, "outsider": outsider, "order_id": row["order_id"]}  # Share only synthetic account identities.

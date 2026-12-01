"""Run the deployment image against generated disposable databases."""  # No ordinary local or Supabase data is selected.

import json  # Supply an explicit frontend origin.
import os  # Pass secrets by environment variable name, never command arguments.
import secrets  # Allocate an owned container name.
import socket  # Allocate a loopback HTTP port.
import subprocess  # Start and remove only this test's container.
import time  # Bound readiness checks.
from typing import Any  # Type HTTP JSON values.
import httpx  # Exercise the actual image over HTTP.
import pytest  # Reuse guarded disposable account/database fixtures.
from traditional_database.connection import connect_database  # Inspect final transactional state.

pytestmark = pytest.mark.integration  # Require the guarded database runner.


@pytest.mark.skipif(not os.environ.get("PROJECT_A_TEST_IMAGE"), reason="Set PROJECT_A_TEST_IMAGE after building the deployment image.")  # Keep default checks independent of Docker builds.
def test_deployment_image(accounts: dict[str, Any]) -> None:  # Verify the unmodified production entrypoint and graph factories.
    assert os.environ["POSTGRES_DB"].startswith("project_a_test_") and os.environ["POSTGRES_HOST"] == "127.0.0.1"  # Recheck isolation before any image process.
    image: str = os.environ["PROJECT_A_TEST_IMAGE"]  # Select a deliberately built image.
    name: str = "project-a-test-" + secrets.token_hex(6)  # Own a unique disposable container.
    with socket.socket() as listener:  # Select an available published port.
        listener.bind(("127.0.0.1", 0))  # Keep the backend private to this laptop.
        port: int = listener.getsockname()[1]  # Save the allocated port.
    environment: dict[str, str] = dict(os.environ)  # Retain Docker context and local generated settings.
    environment.update(POSTGRES_HOST="host.docker.internal", DATABASE_URI=os.environ["DATABASE_URI"].replace("@127.0.0.1:", "@host.docker.internal:"), REDIS_URI=os.environ["REDIS_URI"].replace("127.0.0.1", "host.docker.internal"), PORT="10081", PYTHON_DOTENV_DISABLED="1", CORS_CONFIG=json.dumps({"allow_origins": ["https://project-a-test.vercel.app"]}), LG_RUNTIME_PG_AUTO_MIGRATE="true", LANGSMITH_TRACING="false")  # Use Docker Desktop's host gateway and a nondefault runtime port.
    keys: list[str] = [key for key in environment if key.startswith(("POSTGRES_", "APP_", "PG_")) or key in {"PGSSLMODE", "AGENT_DATA_DB", "DATABASE_URI", "REDIS_URI", "PORT", "PYTHON_DOTENV_DISABLED", "CORS_CONFIG", "LG_RUNTIME_PG_AUTO_MIGRATE", "LANGSMITH_TRACING", "DEEPSEEK_API_KEY", "OPENAI_API_KEY", "LANGGRAPH_RUNTIME_EDITION"}]  # Supply values privately through the Docker client environment.
    command: list[str] = ["docker", "run", "--detach", "--name", name, "--publish", f"127.0.0.1:{port}:10081"]  # Retain this owned container's startup diagnostics until the finally cleanup.
    for key in keys:  # Use Docker's environment-name forwarding syntax.
        command.extend(["--env", key])  # Keep secret values out of the process list.
    try:  # Always remove the owned image process.
        subprocess.run([*command, image], check=True, capture_output=True, env=environment)  # Run the production image without mounted source or configuration files.
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=45, trust_env=False) as client:  # Reach the actual published port.
            deadline: float = time.monotonic() + 90  # Bound imports and runtime migrations.
            ready: bool = False  # Distinguish successful lifespan startup from an early process exit.
            while time.monotonic() < deadline:  # Retry only startup readiness reads.
                try:  # Connection refusal is expected during startup.
                    if client.get("/api/health").status_code == 200:  # Wait for the complete application lifespan.
                        ready = True  # Assert contracts only after actual health succeeds.
                        break  # Start contract assertions only after health succeeds.
                except httpx.TransportError:  # Retry transport errors during startup only.
                    pass  # Do not retry financial writes.
                state: str = subprocess.run(["docker", "inspect", "--format", "{{.State.Status}}", name], capture_output=True, text=True, check=True).stdout.strip()  # Inspect only this test-owned process.
                if state in {"exited", "dead"}:  # Do not wait a full timeout after startup has already failed.
                    break  # Preserve diagnostics below before removing the owned container.
                time.sleep(0.2)  # Avoid busy polling.
            if not ready:  # Surface safe owned-container diagnostics.
                captured: subprocess.CompletedProcess[str] = subprocess.run(["docker", "logs", name], capture_output=True, text=True)  # Read this container only, including the CLI's stderr.
                pytest.fail("Deployment image did not become healthy:\n" + (captured.stdout + captured.stderr)[-9000:])  # Runtime logging excludes authorization values.
            for path in ("/docs", "/api/docs", "/api/openapi.json"):  # Verify native and custom documentation coexist.
                assert client.get(path).status_code == 200  # Preserve the public documentation routes.
            headers: dict[str, dict[str, str]] = {}  # Retain bearer values in memory only.
            for role in ("customer", "seller"):  # Authenticate actual disposable accounts.
                signed_in: httpx.Response = client.post(f"/api/auth/{role}/login", json={"email": role + "@example.com", "password": "synthetic-test-password"})  # Use role-specific authentication.
                assert signed_in.status_code == 200  # Do not print token-bearing responses.
                headers[role] = {"Authorization": "Bearer " + signed_in.json()["access_token"]}  # Keep tokens out of artifacts.
            customer: dict[str, str] = headers["customer"]  # Use the owning customer below.
            seller: dict[str, str] = headers["seller"]  # Use the owning seller below.
            assert client.get("/api/auth/me", headers=customer).json()["wallet_balance_vnd"] == "10000000.00"  # Verify decimal serialization inside Linux.
            assistants: httpx.Response = client.post("/assistants/search", headers=customer, json={})  # Inspect real production graph registrations.
            assert assistants.status_code == 200 and len(assistants.json()) == 2  # Preserve both variants.
            for assistant in assistants.json():  # Compile production graphs without executing model calls.
                assert client.get(f"/assistants/{assistant['assistant_id']}/schemas", headers=customer).status_code == 200  # Verify installed skills, resource packaging, and inspection factories.
            item: httpx.Response = client.post("/api/seller/items", headers=seller, json={"name": "Cotton Tee Container", "current_price_vnd": "100000.00", "stock_quantity": 2})  # Create real inventory through the image.
            assert item.status_code == 201  # Require successful transactional creation.
            order: httpx.Response = client.post("/api/orders", headers=customer, json={"receiver_name": "Container Customer", "receiver_phone": "0901234567", "delivery_address": "Disposable test address", "items": [{"item_id": item.json()["item_id"], "quantity": 1}]})  # Reserve stock without spending funds.
            assert order.status_code == 201 and order.json()["total_amount_vnd"] == "130000.00"  # Confirm authoritative total.
            identity: int = order.json()["order_id"]  # Use the generated order identifier.
            paid: httpx.Response = client.post(f"/api/orders/{identity}/confirm-payment", headers=customer)  # Debit the saved total.
            assert paid.status_code == 200 and paid.json()["wallet_balance_vnd"] == "9870000.00"  # Verify exact wallet subtraction.
            for status in ("shipped", "delivered"):  # Fulfill in the allowed order.
                assert client.patch(f"/api/seller/orders/{identity}/status", headers=seller, json={"status": status}).status_code == 200  # Preserve seller ownership and status checks.
            complaint: httpx.Response = client.post("/api/complaints", headers=customer, json={"order_id": identity, "type": "refund", "description": "Damaged container test item"})  # Submit directly without a model.
            assert complaint.status_code == 201  # Create the refund subtype and historical order state.
            path: str = f"/api/seller/complaints/{complaint.json()['complaint_id']}/review"  # Review the actual complaint.
            approved: httpx.Response = client.patch(path, headers=seller, json={"decision": "approved"})  # Credit the full saved amount.
            assert approved.status_code == 200 and approved.json()["wallet_balance_vnd"] == "10000000.00"  # Restore the starting balance.
            assert client.patch(path, headers=seller, json={"decision": "approved"}).status_code == 409  # Prevent repeated financial effect.
            with connect_database() as connection:  # Inspect only this run's generated business database.
                assert connection.execute("SELECT COUNT(*) AS total FROM public.refund_transaction WHERE order_id=%s", (identity,)).fetchone()["total"] == 1  # Require exactly one actual refund record.
                assert connection.execute("SELECT COUNT(*) AS total FROM agent_data.agent_run_leases").fetchone()["total"] == 0  # Schema inspection takes no execution lease.
        stats: str = subprocess.run(["docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", name], capture_output=True, text=True, check=True).stdout.strip()  # Measure the idle image after deterministic requests.
        print("Deployment image passed traditional flow, graph inspection, and duplicate approval; idle memory:", stats)  # Do not imply a live model/reflection peak measurement.
    finally:  # Preserve every unrelated container and volume.
        assert name.startswith("project-a-test-")  # Recheck the explicit cleanup boundary.
        subprocess.run(["docker", "rm", "--force", name], capture_output=True, check=False)  # Remove only this test-owned container.

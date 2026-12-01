"""Start each backend package independently against generated test storage."""  # Preserve one combined deployment as a separate integration mode.
from collections.abc import Iterator  # Type the owned process lifetime.
from contextlib import contextmanager  # Clean up only the process created by this test.
from pathlib import Path  # Save bounded disposable diagnostics.
import os  # Inherit the guarded runner's local test profile.
import socket  # Allocate an unused loopback port.
import subprocess  # Start the actual standalone entrypoint.
import sys  # Use the tested interpreter and installed distributions.
import tempfile  # Isolate process logs in ignored artifacts.
import time  # Bound readiness checks.
from typing import Any  # Type existing synthetic account fixtures.
import httpx  # Verify actual HTTP responses.
import pytest  # Parametrize the two independent packages.

pytestmark = pytest.mark.integration  # Require explicitly marked disposable databases.


@contextmanager  # Always reap the standalone process.
def standalone(module: str) -> Iterator[httpx.Client]:  # Start exactly one package without the combined runtime.
    with socket.socket() as listener:  # Avoid daily development ports.
        listener.bind(("127.0.0.1", 0))  # Bind only on this machine.
        port: int = listener.getsockname()[1]  # Reuse the allocated port below.
    workspace: Path = Path(__file__).resolve().parents[2]  # Keep evidence under the shared agent workspace.
    descriptor, name = tempfile.mkstemp(prefix="standalone-", suffix=".log", dir=workspace / "artifacts")  # Name this process's diagnostic output.
    os.close(descriptor)  # Release the temporary handle before opening the process log on Windows.
    log: Path = Path(name)  # Reopen the owned log with explicit UTF-8 encoding below.
    environment: dict[str, str] = dict(os.environ)  # Retain only the runner's explicitly selected disposable profile.
    with log.open("w", encoding="utf-8") as output:  # Exclude credentials from arguments and output.
        process: subprocess.Popen[Any] = subprocess.Popen([sys.executable, "-m", module, "--port", str(port)], env=environment, stdout=output, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)  # Launch the real package command.
        try:  # Wait only for liveness before asserting its own routes.
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=30, trust_env=False) as client:  # Call loopback HTTP directly.
                deadline: float = time.monotonic() + 60  # Bound imports and native store setup.
                while time.monotonic() < deadline and process.poll() is None:  # Wait for the actual process lifespan.
                    try:  # Connection refusal is expected during startup.
                        if client.get("/api/health").status_code == 200:  # Require the owning app to be healthy.
                            break  # Run contract checks only after successful startup.
                    except httpx.TransportError:  # Retry readiness reads only.
                        pass  # Never retry a financial operation automatically.
                    time.sleep(0.2)  # Avoid busy polling.
                else:  # Surface diagnostics for this owned process only.
                    pytest.fail("Standalone startup failed:\n" + log.read_text(encoding="utf-8")[-7000:])  # No operator configuration file is read.
                yield client  # Exercise this independently running package.
        finally:  # Leave user-started servers untouched.
            process.terminate()  # Stop only this test's process.
            process.wait(timeout=20)  # Reap before disposable database cleanup.


def test_traditional_starts_without_native_routes(accounts: dict[str, Any]) -> None:  # Traditional development needs no agent API server.
    with standalone("traditional_api.serve") as client:  # Run only the FastAPI package.
        assert client.get("/api/items").status_code == 200  # Read the centralized catalog schema.
        assert client.post("/assistants/search", json={}).status_code == 404  # Native graph routes are absent.
        result: httpx.Response = client.post("/api/auth/customer/login", json={"email": "customer@example.com", "password": "synthetic-test-password"})  # Verify the actual standalone authentication path.
        assert result.status_code == 200  # Avoid printing a token-bearing response.


def test_agent_starts_without_traditional_routes(accounts: dict[str, Any]) -> None:  # Agent development needs no traditional package server.
    from traditional_services.authentication import issue_token  # The fixture acts as the independent token issuer.
    token: str = issue_token(accounts["customer"])["access_token"]  # Use the shared bearer contract in memory only.
    with standalone("agent_api.serve") as client:  # Run native LangHost and agent management only.
        headers: dict[str, str] = {"Authorization": "Bearer " + token}  # Let the agent verifier resolve current identity independently.
        assert client.get("/api/items", headers=headers).status_code == 404  # Traditional catalog endpoints are absent.
        response: httpx.Response = client.post("/assistants/search", headers=headers, json={})  # Discover production graph factories without running a model.
        assert response.status_code == 200 and len(response.json()) == 1  # Preserve the protected native graph identifiers.
        assert client.get("/api/optimaval/usage", headers=headers).status_code == 200  # Register agent-owned management endpoints.

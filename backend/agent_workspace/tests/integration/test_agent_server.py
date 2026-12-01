"""Exercise production auth, factories, and custom routes through langgraph dev."""  # Substitute only external model and embedding dependencies.

from collections.abc import Iterator  # Type the real server fixture lifetime.
import json  # Generate isolated server configuration.
import os  # Pass disposable database settings to the child process.
from pathlib import Path  # Keep server state and logs in ignored artifacts.
import socket  # Choose an unused loopback server port.
import subprocess  # Start the actual LangGraph development server.
import sys  # Reuse the installed project environment.
import tempfile  # Isolate server artifacts per run.
import time  # Wait for readiness and queued memory completion.
from typing import Any  # Type native JSON API responses.
import httpx  # Call actual HTTP endpoints rather than an application mock.
import pytest  # Define the disposable server integration fixture.
from traditional_database.connection import connect_database  # Inspect actual background reflection markers.

pytestmark = pytest.mark.integration  # Require the explicitly provisioned test database.


@pytest.fixture  # Start one production-configured server for this scenario.
def server(accounts: dict[str, Any]) -> Iterator[httpx.Client]:  # Reuse the account fixture's disposable database only.
    workspace: Path = Path(__file__).resolve().parents[2]  # Locate test helpers and artifacts.
    folder: Path = Path(tempfile.mkdtemp(prefix="agent-server-", dir=workspace / "artifacts"))  # Isolate checkpoint state and logs.
    configuration: dict[str, Any] = {"python_version": "3.11", "dependencies": ["../../../agent", "../../../fastapi", "../../helpers"], "graphs": {"agent_with_security_control": "../../helpers/server_fixture.py:secure_agent", "agent_without_security_control": "../../helpers/server_fixture.py:comparison_agent"}, "auth": {"path": "../../../agent/src/agent_api/agent_auth.py:auth", "disable_studio_auth": True}, "http": {"app": "../../../app.py:app", "enable_custom_route_auth": False}}  # Use the production auth and app with deterministic provider adapters.
    path: Path = folder / "langgraph.json"  # Keep generated config out of production source.
    path.write_text(json.dumps(configuration), encoding="utf-8")  # Store paths and settings without credentials.
    with socket.socket() as listener:  # Select a free loopback port.
        listener.bind(("127.0.0.1", 0))  # Bind only on the local machine.
        port: int = listener.getsockname()[1]  # Capture the assigned port.
    environment: dict[str, str] = dict(os.environ)  # Inherit only the helper's disposable application settings.
    environment.update({"PYTHONPATH": os.pathsep.join([str(workspace / "helpers"), str(workspace.parent)]), "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", "LANGGRAPH_CLI_NO_ANALYTICS": "1", "LANGSMITH_TRACING": "false", "LANGSMITH_API_KEY": "test-placeholder", "LANGSMITH_ENDPOINT": "http://127.0.0.1:9"})  # Block external tracing and use local fake providers.
    with connect_database() as connection:  # Create a completion marker for detached memory work.
        connection.execute("CREATE TABLE public.reflection_events (account_id integer NOT NULL, final_turn boolean NOT NULL DEFAULT false)")  # Keep fixture data minimal and synthetic.
    log: Path = folder / "server.log"  # Save disposable diagnostic output only.
    with log.open("w", encoding="utf-8") as output:  # Capture child errors instead of hiding startup failures.
        driver: str = environment.get("PROJECT_A_SERVER_DRIVER", "official")  # Reuse the same assertions for both serving runtimes.
        command: list[str] = [sys.executable, str(workspace.parent / "serve.py"), "--config", str(path), "--port", str(port)] if driver == "langhost" else [sys.executable, "-c", "from langgraph_cli.cli import cli; cli()", "dev", "--config", str(path), "--no-browser", "--no-reload", "--port", str(port)]  # Exercise the actual production entrypoint without reload.
        process: subprocess.Popen[Any] = subprocess.Popen(command, cwd=folder, env=environment, stdout=output, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)  # Keep the helper window hidden.
        try:  # Always terminate the isolated server afterward.
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=30, trust_env=False) as client:  # Use actual loopback HTTP calls.
                deadline: float = time.monotonic() + 60  # Bound server startup time.
                while time.monotonic() < deadline and process.poll() is None:  # Wait for application lifespan startup.
                    try:  # Connection refusal is expected while the process starts.
                        if client.get("/api/health").status_code == 200:  # Require the real custom route to be ready.
                            break  # Continue with integration assertions.
                    except httpx.TransportError:  # Retry only temporary local startup failures.
                        pass  # Wait for the next readiness attempt.
                    time.sleep(0.2)  # Avoid busy polling.
                else:  # Surface the actual child startup error.
                    pytest.fail("Agent Server failed to start:\n" + log.read_text(encoding="utf-8")[-12000:])  # Report diagnostic context without environment values.
                def restart_server() -> None:  # Reuse the same conversation database and HTTP address.
                    nonlocal process  # Replace only this fixture's owned process.
                    process.terminate()  # Simulate a backend process restart.
                    process.wait(timeout=20)  # Release the port before starting its replacement.
                    process = subprocess.Popen(command, cwd=folder, env=environment, stdout=output, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)  # Reopen the same PostgreSQL conversations.
                    deadline: float = time.monotonic() + 60  # Bound restart readiness.
                    while time.monotonic() < deadline and process.poll() is None:  # Wait for its application lifespan.
                        try:  # The port is briefly unavailable during restart.
                            if client.get("/api/health").status_code == 200:
                                return  # Resume assertions only after readiness.
                        except httpx.TransportError:
                            pass  # Retry connection setup during startup only.
                        time.sleep(0.2)  # Avoid busy polling.
                    pytest.fail("LangHost restart did not become healthy.")  # Keep logs in the fixture artifact directory.
                client.restart_server = restart_server  # type: ignore[attr-defined] # Expose restart only to workspace tests.
                yield client  # Exercise production routes and graph factories.
        finally:  # Stop only the process created by this fixture.
            process.terminate()  # Prevent a lingering local server after assertion failures.
            process.wait(timeout=20)  # Reap the process before database cleanup.


def test_real_server_account_isolation_and_background_memory(server: httpx.Client, accounts: dict[str, Any]) -> None:  # Validate both public interfaces and detached memory execution.
    def sign_in(email: str) -> dict[str, str]:  # Obtain an actual application access token.
        response: httpx.Response = server.post("/api/auth/login", json={"email": email, "password": "synthetic-test-password"})  # Use the public custom login endpoint.
        assert response.status_code == 200, response.text  # Require verified login through the real server.
        return {"Authorization": "Bearer " + response.json()["access_token"]}  # Return the public bearer header.
    alice: dict[str, str] = sign_in("customer@example.com")  # Authenticate the owning customer.
    bob: dict[str, str] = sign_in("other@example.com")  # Authenticate an unrelated customer.
    seller: dict[str, str] = sign_in("seller@example.com")  # Authenticate the order's seller.
    assert server.get("/api/health").json() == {"status": "healthy"}  # Preserve public health behavior.
    assert server.get("/api/openapi.json").status_code == 200  # Expose custom API documentation without replacing native routes.
    assistants: httpx.Response = server.post("/assistants/search", headers=alice, json={})  # Discover default graph assistants.
    assert assistants.status_code == 200, assistants.text  # Allow authenticated graph discovery.
    assert {item["graph_id"] for item in assistants.json()} == {"agent_with_security_control", "agent_without_security_control"}  # Expose both intended variants.
    thread: httpx.Response = server.post("/threads", headers=alice, json={"metadata": {"owner": "forged-owner"}})  # Attempt to forge ownership on creation.
    assert thread.status_code == 200, thread.text  # Create the authenticated owner's conversation.
    thread_id: str = thread.json()["thread_id"]  # Use the actual server thread identifier.
    assert thread.json()["metadata"]["owner"] == str(accounts["customer"].account_id)  # Overwrite caller-authored owner metadata.
    assert server.get(f"/threads/{thread_id}", headers=bob).status_code in (403, 404)  # Hide another account's conversation.
    assert server.post(f"/threads/{thread_id}/state", headers=alice, json={"values": {"role": "seller"}}).status_code == 403  # Reject raw checkpoint mutation.
    for variant in ("agent_with_security_control", "agent_without_security_control"):  # Exercise both real server factories.
        response: httpx.Response = server.post(f"/threads/{thread_id}/runs/wait", headers=alice, json={"assistant_id": variant, "input": {"messages": [{"role": "user", "content": "Hello"}]}, "context": {}})  # Run the native compiled graph asynchronously.
        assert response.status_code == 200 and "messages" in response.json(), response.text  # Require actual graph completion.
    assert server.post(f"/threads/{thread_id}/runs/wait", headers=bob, json={"assistant_id": "agent_with_security_control", "input": {"messages": [{"role": "user", "content": "Hello"}]}}).status_code in (403, 404)  # Deny cross-account run creation.
    denied: httpx.Response = server.post("/store/items", headers=alice, json={"namespace": ["other-account"], "key": "secret"})  # Try bypassing application memory scoping.
    assert denied.status_code in (403, 405), denied.text  # Reject direct store access or unsupported methods.
    paused: httpx.Response = server.post(f"/threads/{thread_id}/runs/wait", headers=alice, json={"assistant_id": "agent_with_security_control", "input": {"messages": [{"role": "user", "content": f"refund {accounts['order_id']}"}]}, "context": {}})  # Reach the production refund review boundary.
    assert paused.status_code == 200 and paused.json().get("__interrupt__"), paused.text  # Pause before a business write.
    with connect_database() as connection:  # Check resource ownership while waiting for a reviewer.
        assert connection.execute("SELECT COUNT(*) AS total FROM agent_data.agent_run_leases").fetchone()["total"] == 0  # Release whole-run capacity while interrupted.
    rejected: httpx.Response = server.post(f"/threads/{thread_id}/runs/wait", headers=bob, json={"assistant_id": "agent_with_security_control", "command": {"resume": {"type": "approve"}}})  # Attempt another account's review decision.
    assert rejected.status_code in (403, 404)  # Deny cross-account resume.
    resumed: httpx.Response = server.post(f"/threads/{thread_id}/runs/wait", headers=alice, json={"assistant_id": "agent_with_security_control", "command": {"resume": {"type": "approve"}}, "context": {}})  # Resume as the actual conversation owner.
    assert resumed.status_code == 200 and not resumed.json().get("__interrupt__"), resumed.text  # Execute the approved action under a fresh lease.
    with connect_database() as connection:  # Read the complaint created by the actual agent tool.
        complaint_id: int = connection.execute("SELECT complaint_id FROM public.complaint").fetchone()["complaint_id"]  # Obtain the deterministic shared-service result.
    approved: httpx.Response = server.post("/api/approve_customer_refund_complaint", headers=seller, json={"complaint_id": complaint_id})  # Use the traditional form endpoint in the same server.
    assert approved.status_code == 200 and approved.json()["wallet_balance_vnd"] == "10000123.45", approved.text  # Credit exactly once without a graph run.
    with server.stream("POST", f"/threads/{thread_id}/runs/stream", headers=alice, json={"assistant_id": "agent_with_security_control", "input": {"messages": [{"role": "user", "content": "Remember this completed turn"}]}, "on_disconnect": "continue"}) as detached:  # Start a real streaming connection.
        assert detached.status_code == 200  # Require server acceptance before closing the socket.
        next(detached.iter_lines())  # Receive the initial server event before disconnecting.
    alice.clear()  # Simulate client logout and closing its authenticated connection.
    deadline: float = time.monotonic() + 15  # Bound completion of the delayed memory job.
    while time.monotonic() < deadline:  # Observe the detached job from the test database only.
        with connect_database() as connection:  # Do not authenticate as the logged-out client again.
            count: int = connection.execute("SELECT COUNT(*) AS total FROM public.reflection_events WHERE account_id = %s AND final_turn", (accounts["customer"].account_id,)).fetchone()["total"]  # Observe the exact detached turn rather than previous mandatory reflections.
        if count:  # The actual server-owned executor finished after logout.
            break  # Accept the detached-memory behavior.
        time.sleep(0.1)  # Avoid busy polling while the job is queued.
    assert count == 1  # Finish one memory job without the browser session or token.


@pytest.mark.skipif(os.environ.get("PROJECT_A_SERVER_DRIVER") != "langhost", reason="Requires the PostgreSQL conversation runtime and local Redis.")  # Keep the official development-server suite separate.
def test_langhost_restart_preserves_owner_conversation(server: httpx.Client, accounts: dict[str, Any]) -> None:  # Verify durable state independently of the client connection.
    login: httpx.Response = server.post("/api/auth/login", json={"email":"customer@example.com", "password":"synthetic-test-password"})  # Authenticate a synthetic owner.
    headers: dict[str, str] = {"Authorization": "Bearer " + login.json()["access_token"]}  # Keep the token private.
    thread: dict[str, Any] = server.post("/threads", headers=headers, json={}).json()  # Create a persisted owner-scoped thread.
    identity: str = thread["thread_id"]  # Save the actual generated identifier.
    run: httpx.Response = server.post(f"/threads/{identity}/runs/wait", headers=headers, json={"assistant_id":"agent_with_security_control", "input":{"messages":[{"role":"user","content":"Hello"}]}, "context": {}})  # Save a real compiled-graph checkpoint.
    assert run.status_code == 200, run.text  # Require completed execution before restart.
    server.restart_server()  # type: ignore[attr-defined] # Restart only this test's owned backend process.
    saved: httpx.Response = server.get(f"/threads/{identity}/state", headers=headers)  # Retrieve the owner checkpoint from PostgreSQL.
    assert saved.status_code == 200 and saved.json()["values"]["messages"]  # Messages must survive the backend restart.
    workspace: Path = Path(__file__).resolve().parents[2]  # Locate this test's local Compose dependencies.
    subprocess.run(["docker", "compose", "--env-file", str(workspace.parent / ".env.local"), "-f", str(workspace.parent / "compose.local.yaml"), "restart", "redis"], check=True, capture_output=True)  # Restart only the explicitly named local Redis container.
    deadline: float = time.monotonic() + 20  # Allow Redis subscribers to reconnect.
    while time.monotonic() < deadline:  # Inspect saved state rather than resubmitting the business action.
        try:
            saved = server.get(f"/threads/{identity}/state", headers=headers)  # Conversation truth remains in PostgreSQL.
            if saved.status_code == 200:
                break  # The backend can serve the saved conversation again.
        except httpx.TransportError:
            pass  # Retry only during reconnection.
        time.sleep(0.2)  # Avoid busy polling.
    assert saved.status_code == 200 and saved.json()["values"]["messages"]  # Redis restart must not delete PostgreSQL checkpoints.

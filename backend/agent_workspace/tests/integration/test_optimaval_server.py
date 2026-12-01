"""Verify Optimaval through the real LangHost server and disposable PostgreSQL."""  # Provider adapters are deterministic workspace fixtures.

import json  # Inspect actual server-sent events.
import time  # Wait for accepted reflection work.
from typing import Any  # Type synthetic fixtures and API payloads.
import httpx  # Use actual native and custom HTTP routes.
import pytest  # Reuse the guarded local integration runner.
from test_agent_server import server  # Reuse the existing real server lifecycle.
from traditional_database.connection import connect_database  # Inspect committed wallet and execution lease results.

pytestmark = pytest.mark.integration  # Require uniquely named disposable databases.


def login(server: httpx.Client, email: str) -> dict[str, str]:  # Obtain the real application bearer credential.
    response: httpx.Response = server.post("/api/auth/login", json={"email": email, "password": "synthetic-test-password"})  # Keep credentials local and synthetic.
    assert response.status_code == 200  # Require database-backed authentication.
    return {"Authorization": "Bearer " + response.json()["access_token"]}  # Never print the token.


def test_reverse_location_combined_boundary(server: httpx.Client, accounts: dict[str, Any]) -> None:  # Keep the new route protected on the actual combined server.
    path: str = "/api/optimaval/location/reverse"  # Agent-owned management coexists with native and traditional APIs.
    coordinates: dict[str, float] = {"latitude": 21.0285, "longitude": 105.8542}  # Use public synthetic coordinates only.
    assert server.post(path, json=coordinates).status_code == 401  # Do not allow guests to consume provider quota.
    owner: dict[str, str] = login(server, "customer@example.com")  # Exercise real database-backed authentication.
    invalid: httpx.Response = server.post(path, headers=owner, json={**coordinates, "account_id": accounts["other"].account_id})  # Never allow caller-supplied identity.
    assert invalid.status_code == 422  # Reject before provider access.
    unavailable: httpx.Response = server.post(path, headers=owner, json=coordinates)  # The guarded runner deliberately blanks the provider key.
    assert unavailable.status_code == 503 and unavailable.json()["detail"]["code"] == "location_not_configured"  # Keep safe fallback compatible with native routes.


def test_conversation_contract_and_diagnostics(server: httpx.Client, accounts: dict[str, Any]) -> None:  # Exercise immutable modes, private state, and owner-scoped inspection.
    owner: dict[str, str] = login(server, "customer@example.com")  # Authenticate the owning customer.
    other: dict[str, str] = login(server, "other@example.com")  # Authenticate a separate customer.
    thread: dict[str, Any] = server.post("/threads", headers=owner, json={"metadata": {"title": "Optimaval test", "security_mode": "secure", "thinking_mode": "off", "graph_id": "agent_with_security_control"}}).json()  # Bind the graph once.
    identity: str = thread["thread_id"]  # Use the accepted native identifier.
    result: httpx.Response = server.post(f"/threads/{identity}/runs/wait", headers=owner, json={"assistant_id": "agent_with_security_control", "input": {"messages": [{"role": "user", "content": "Hello Optimaval"}]}})  # Run the actual compiled graph.
    assert result.status_code == 200, result.text  # Require real execution and checkpoint persistence.
    state: dict[str, Any] = server.get(f"/threads/{identity}/state", headers=owner).json()  # Read server-authored private presentation channels.
    assert state["values"]["display_history"][0]["content"] == "Hello Optimaval"  # Preserve the user-facing transcript.
    assert any(message["content"] == "Completed test response." for message in state["values"]["display_history"])  # Save the final answer separately from model context.
    diagnostics: httpx.Response = server.get(f"/api/optimaval/threads/{identity}/diagnostics", headers=owner)  # Inspect without acquiring another execution lease.
    assert diagnostics.status_code == 200 and diagnostics.json()["diagnostics"]["calls"][0]["total_tokens"] == 2, diagnostics.text  # Use known provider usage rather than invented zeros.
    assert server.get(f"/api/optimaval/threads/{identity}/diagnostics", headers=other).status_code == 404  # Hide another account's measurements.
    usage: dict[str, Any] = server.get("/api/optimaval/usage", headers=owner).json()  # Read exact database counters.
    assert usage["tokens"]["used"] == 2 and usage["tokens"]["reserved"] == 0 and usage["concurrency"]["account_active"] == 0  # Verify settlement and lease release.
    assert server.patch(f"/threads/{identity}", headers=owner, json={"metadata": {"title": "Renamed", "thinking_mode": "low"}}).status_code == 200  # Permit narrowly validated preferences.
    for metadata in ({"owner": str(accounts["other"].account_id)}, {"security_mode": "comparison"}, {"graph_id": "agent_without_security_control"}):  # Reject policy and ownership mutation.
        assert server.patch(f"/threads/{identity}", headers=owner, json={"metadata": metadata}).status_code == 403  # Preserve fixed conversation identity and mode.
    assert server.post(f"/threads/{identity}/state", headers=owner, json={"values": {"display_history": []}}).status_code == 403  # Reject raw checkpoint writes.
    for flag in ("longterm_memory_middleware_enabled", "human_in_the_loop_middleware_enabled", "agent_action_budget_middleware_enabled"):  # Check all removed run switches.
        response: httpx.Response = server.post(f"/threads/{identity}/runs/wait", headers=owner, json={"assistant_id": "agent_with_security_control", "input": {"messages": [{"role": "user", "content": "Hello"}]}, "context": {flag: False}})  # Attempt a retired option.
        assert response.status_code == 422, response.text  # Reject before accepting work.
    assert server.post(f"/threads/{identity}/runs/wait", headers=owner, json={"assistant_id": "agent_without_security_control", "input": {"messages": [{"role": "user", "content": "Hello"}]}}).status_code == 422  # The retired graph is not registered.
    assert server.post(f"/threads/{identity}/runs/wait", headers=owner, json={"assistant_id": "agent_with_security_control", "input": {"display_history": [], "messages": []}}).status_code == 422  # Keep private channels outside public input.
    assert server.delete(f"/threads/{identity}", headers=other).status_code in (403, 404)  # Deny cross-account deletion.
    assert server.delete(f"/threads/{identity}", headers=owner).status_code == 204  # Permit confirmed owner deletion.


@pytest.mark.parametrize("graph", ["agent_with_security_control"])  # Require human review in both variants.
def test_mandatory_review_and_native_stream(server: httpx.Client, accounts: dict[str, Any], graph: str) -> None:  # Execute both deterministic refund actions with real checkpoints.
    owner: dict[str, str] = login(server, "customer@example.com")  # Own the request conversation.
    seller: dict[str, str] = login(server, "seller@example.com")  # Own the approval conversation.
    thread: str = server.post("/threads", headers=owner, json={}).json()["thread_id"]  # Retain native compatibility for ordinary callers.
    paused: httpx.Response = server.post(f"/threads/{thread}/runs/wait", headers=owner, json={"assistant_id": graph, "input": {"messages": [{"role": "user", "content": f"refund {accounts['order_id']}"}]}})  # Supply no opt-in review flag.
    assert paused.status_code == 200 and paused.json().get("__interrupt__"), paused.text  # Always pause before the write.
    interrupt: dict[str, Any] = paused.json()["__interrupt__"][0]  # Use the actual per-call interrupt ID.
    with connect_database() as connection:  # Inspect before any approval.
        assert connection.execute("SELECT count(*) AS n FROM public.complaint").fetchone()["n"] == 0  # No business write before review.
        assert connection.execute("SELECT count(*) AS n FROM agent_data.agent_run_leases").fetchone()["n"] == 0  # Release capacity while paused.
    decision: dict[str, Any] = {"type": "edit", "edited_action": {"name": "request_customer_refund", "args": {"order_id": accounts["order_id"], "description": "Edited in Optimaval"}}}  # Exercise edited arguments through native review.
    resumed: httpx.Response = server.post(f"/threads/{thread}/runs/wait", headers=owner, json={"assistant_id": graph, "command": {"resume": {interrupt["id"]: decision}}})  # Resume this exact interrupt.
    assert resumed.status_code == 200 and not resumed.json().get("__interrupt__"), resumed.text  # Complete with a fresh Secure lease when applicable.
    complaint: int = server.get("/api/complaints", headers=owner).json()["complaints"][0]["complaint_id"]  # Inspect the actual shared-service result.
    seller_thread: str = server.post("/threads", headers=seller, json={}).json()["thread_id"]  # Create a distinct seller-owned conversation.
    approval: dict[str, Any] = server.post(f"/threads/{seller_thread}/runs/wait", headers=seller, json={"assistant_id": graph, "input": {"messages": [{"role": "user", "content": f"approve {complaint}"}]}}).json()  # Pause before wallet credit.
    approval_id: str = approval["__interrupt__"][0]["id"]  # Bind approval to the seller's checkpoint.
    with server.stream("POST", f"/threads/{seller_thread}/runs/stream", headers=seller, json={"assistant_id": graph, "command": {"resume": {approval_id: {"type": "approve"}}}, "stream_mode": ["values", "messages-tuple", "custom"], "stream_resumable": True, "on_disconnect": "continue"}) as stream:  # Use the same stream modes as the official JavaScript client.
        assert stream.status_code == 200  # Accept a native resumable stream.
        events: str = "\n".join(stream.iter_lines())  # Consume actual server-sent events.
    assert "optimaval_diagnostics" in events and "event: error" not in events.lower(), events[-2000:]  # Receive live sanitized measurements.
    with connect_database() as connection:  # Verify exact-once financial results.
        assert connection.execute("SELECT count(*) AS n FROM public.refund_transaction").fetchone()["n"] == 1  # Insert one actual refund record.
        balance: Any = connection.execute("SELECT wallet_balance_vnd FROM public.customer WHERE customer_id=%s", (accounts["customer"].account_id,)).fetchone()["wallet_balance_vnd"]  # Inspect the committed wallet.
    assert str(balance) == "10000123.45"  # Credit the full stored amount exactly once.


def test_memory_and_documents_real_store(server: httpx.Client, accounts: dict[str, Any]) -> None:  # Use deterministic embeddings with actual PostgreSQL storage.
    customer: dict[str, str] = login(server, "customer@example.com")  # Check customer memory and public retrieval.
    seller: dict[str, str] = login(server, "seller@example.com")  # Own the document uploads.
    outsider: dict[str, str] = login(server, "outsider@example.com")  # Keep another seller isolated.
    assert server.get("/api/optimaval/memory").status_code == 401  # Protect memory by default.
    memories: dict[str, Any] = server.get("/api/optimaval/memory", headers=customer).json()  # Read an empty account without embedding calls.
    assert [item["type"] for item in memories["memories"]] == ["semantic", "episodic", "procedural"]  # Return exactly three records.
    assert server.get("/api/optimaval/documents", headers=customer).status_code == 403  # Exclude customer document management.
    public: httpx.Response = server.post("/api/optimaval/documents", headers=seller, files={"file": ("policy.txt", b"Saffron refunds include shipping.", "text/plain")}, data={"visibility": "public"})  # Publish a seller-owned public file.
    assert public.status_code == 201, public.text  # Require complete indexing.
    identity: str = public.json()["document_id"]  # Use the actual persisted catalog identifier.
    repeat: httpx.Response = server.post("/api/optimaval/documents", headers=seller, files={"file": ("policy.txt", b"Saffron refunds include shipping.", "text/plain")}, data={"visibility": "public"})  # Repeat identical bytes and scope.
    assert repeat.json()["reused"] and repeat.json()["document_id"] == identity  # Avoid duplicate embeddings and catalog rows.
    private: httpx.Response = server.post("/api/optimaval/documents", headers=seller, files={"file": ("private.md", b"Saffron internal seller instructions.", "text/markdown")}, data={"visibility": "private"})  # Index a separate private scope.
    assert private.status_code == 201, private.text  # Support Markdown uploads.
    assert len(server.get("/api/optimaval/documents", headers=seller).json()["documents"]) == 2  # List file metadata for both scopes.
    assert server.get("/api/optimaval/documents", headers=outsider).json()["documents"] == []  # Do not expose another seller's public file list.
    assert server.delete(f"/api/optimaval/documents/{identity}", headers=outsider).status_code == 404  # Protect public-document deletion too.
    rejected: httpx.Response = server.post("/api/optimaval/documents", headers=seller, files={"file": ("test.txt", b"Example", "text/plain")}, data={"visibility": "public", "owner_account_id": "999"})  # Attempt an undeclared ownership field.
    assert rejected.status_code == 422  # Never accept caller-authored document ownership.
    assert server.delete(f"/api/optimaval/documents/{identity}", headers=seller).status_code == 204  # Delete text and vectors behind the catalog entry.
    assert len(server.get("/api/optimaval/documents", headers=seller).json()["documents"]) == 1  # Preserve the private file.
    assert server.request("DELETE", "/api/optimaval/memory/semantic", headers=customer, json={"account_id": 999}).status_code == 422  # Reject identity fields on bodyless memory clears.
    assert server.delete("/api/optimaval/memory/semantic", headers=customer).status_code == 204  # Clear an empty type without creating extra buckets.


def test_fixed_conversation_review_rejects_stale_decisions(server: httpx.Client, accounts: dict[str, Any]) -> None:  # Validate the same per-call mapping used by the browser.
    owner: dict[str, str] = login(server, "customer@example.com")  # Bind review to the owning account.
    other: dict[str, str] = login(server, "other@example.com")  # Attempt cross-account cancellation and resume.
    thread: str = server.post("/threads", headers=owner, json={"metadata": {"security_mode": "secure", "thinking_mode": "low"}}).json()["thread_id"]  # Fix graph and preferences once.
    response: httpx.Response = server.post(f"/threads/{thread}/runs/wait", headers=owner, json={"assistant_id": "agent_with_security_control", "input": {"messages": [{"role": "user", "content": f"refund {accounts['order_id']}"}]}})  # Reach the actual review boundary.
    assert response.status_code == 200 and response.json().get("__interrupt__"), response.text  # Pause before any complaint write.
    assert server.delete(f"/threads/{thread}", headers=owner).status_code == 409  # Keep an unresolved refund review visible until it is decided.
    identifier: str = response.json()["__interrupt__"][0]["id"]  # Use the real native identifier.
    from agent_api.agent_auth import pending_reviews  # Verify the checkpoint contract used by the browser's recovery loader.
    assert identifier in pending_reviews(server.get(f"/threads/{thread}/state", headers=owner).json()["tasks"])  # Current native task state carries the actual pending review.
    assert server.patch(f"/threads/{thread}", headers=owner, json={"metadata": {"thinking_mode": "max"}}).status_code == 409  # Keep interrupted settings immutable.
    invalid: dict[str, Any] = {"type": "edit", "edited_action": {"name": "approve_customer_refund_complaint", "args": {"complaint_id": 1}}}  # Attempt to switch the proposed tool.
    for decision in (invalid, {"type": "approve", "account_id": 999}):  # Reject undeclared review controls.
        rejected: httpx.Response = server.post(f"/threads/{thread}/runs/wait", headers=owner, json={"assistant_id": "agent_with_security_control", "command": {"resume": {identifier: decision}}})  # Keep this review pending after validation.
        assert rejected.status_code == 422, rejected.text  # Fail before accepting another run.
    assert server.post(f"/threads/{thread}/runs/wait", headers=other, json={"assistant_id": "agent_with_security_control", "command": {"resume": {identifier: {"type": "approve"}}}}).status_code == 404  # Hide the review from another account.
    completed: httpx.Response = server.post(f"/threads/{thread}/runs/wait", headers=owner, json={"assistant_id": "agent_with_security_control", "command": {"resume": {identifier: {"type": "reject", "message": "Do not submit."}}}, "context": {"thinking_mode": "max"}})  # Resolve the exact interrupt using its saved Low preference.
    assert completed.status_code == 200 and not completed.json().get("__interrupt__"), completed.text  # Finalize rejection without a business action.
    assert not pending_reviews(server.get(f"/threads/{thread}/state", headers=owner).json()["tasks"])  # Completed checkpoint tasks must not restore an older thread-level review.
    replay: httpx.Response = server.post(f"/threads/{thread}/runs/wait", headers=owner, json={"assistant_id": "agent_with_security_control", "command": {"resume": {identifier: {"type": "approve"}}}})  # Replay an obsolete approval.
    assert replay.status_code == 409, replay.text  # Keep a stale decision from creating another run.
    with connect_database() as connection:  # Inspect transactional and capacity results.
        assert connection.execute("SELECT count(*) AS n FROM public.complaint").fetchone()["n"] == 0  # Rejection makes no business write.
        assert connection.execute("SELECT count(*) AS n FROM agent_data.agent_run_leases").fetchone()["n"] == 0  # Release every resumed-run lease.


def test_secure_cancellation_is_owner_checked_and_releases_capacity(server: httpx.Client, accounts: dict[str, Any]) -> None:  # Exercise the actual native Stop endpoint in Secure mode.
    owner: dict[str, str] = login(server, "customer@example.com")  # Own the accepted work.
    other: dict[str, str] = login(server, "other@example.com")  # Attempt another account's cancellation.
    thread: str = server.post("/threads", headers=owner, json={"metadata": {"security_mode": "secure"}}).json()["thread_id"]  # Fix the Secure graph association.
    accepted: httpx.Response = server.post(f"/threads/{thread}/runs", headers=owner, json={"assistant_id": "agent_with_security_control", "input": {"messages": [{"role": "user", "content": "Slow response"}]}})  # Start one controlled slow provider fixture.
    assert accepted.status_code == 200, accepted.text  # Require an actual accepted background run.
    identity: str = accepted.json()["run_id"]  # Use the native run identifier.
    assert server.get(f"/threads/{thread}/runs/{identity}", headers=other).status_code in (403, 404)  # Hide cross-account run reads too.
    path: str = f"/threads/{thread}/runs/{identity}/cancel?wait=1&action=interrupt"  # Match the official client's Stop request.
    assert server.post(path, headers=other).status_code in (403, 404)  # Deny cancellation of another account's execution.
    assert server.post(path, headers=owner).status_code == 200  # Wait for the native cancellation result without rolling back committed writes.
    cleanup_deadline: float = time.monotonic() + 5  # Native cancellation can publish its terminal result before factory cleanup commits.
    remaining: int = 1  # Require actual release rather than assuming cancellation freed capacity.
    while remaining and time.monotonic() < cleanup_deadline:  # Observe cleanup without retrying any write.
        with connect_database() as connection:  # Use a fresh committed read.
            remaining = connection.execute("SELECT count(*) AS n FROM agent_data.agent_run_leases").fetchone()["n"]  # Check exact lease state.
        if remaining:  # Wait only while asynchronous finalization remains visible.
            time.sleep(0.05)  # Keep cleanup verification bounded.
    assert remaining == 0  # The next deliberate run must have available capacity.
    resumed: httpx.Response = server.post(f"/threads/{thread}/runs/wait", headers=owner, json={"assistant_id": "agent_with_security_control", "input": {"messages": [{"role": "user", "content": "Hello after stopping"}]}})  # A cancellation without review must permit a deliberate next turn.
    assert resumed.status_code == 200 and not resumed.json().get("__interrupt__"), resumed.text  # Do not mistake native interrupted status for an undecided refund.
    assert server.delete(f"/threads/{thread}", headers=owner).status_code == 204  # Permit deletion after accepted work is finished.

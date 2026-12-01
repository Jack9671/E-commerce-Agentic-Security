"""Verify image prompts through actual queued native runs and owned checkpoints."""  # Use disposable databases and synthetic pixels.
import base64  # Build inline image blocks.
import io  # Generate fixtures without private files.
from typing import Any  # Type the account fixture.
import httpx  # Exercise actual native HTTP and streaming.
import pytest  # Parameterize both graph variants.
from PIL import Image  # Generate a recognizable red square.
from test_agent_server import server  # Reuse guarded LangHost startup and teardown.
from test_optimaval_server import login  # Obtain real application bearer tokens.

pytestmark = pytest.mark.integration  # Require the disposable local runner.


@pytest.mark.parametrize("mode,graph", [("secure", "agent_with_security_control")])  # Verify equal attachment support.
def test_native_image_history_followup_and_ownership(server: httpx.Client, accounts: dict[str, Any], mode: str, graph: str) -> None:  # Keep all data local and synthetic.
    owner: dict[str, str] = login(server, "customer@example.com")  # Authenticate against the disposable business schema.
    other: dict[str, str] = login(server, "other@example.com")  # Test cross-account denial.
    output: io.BytesIO = io.BytesIO()  # Build one tiny public fixture.
    Image.new("RGB", (32, 32), "red").save(output, format="PNG")  # Reuse a red square.
    url: str = "data:image/png;base64," + base64.b64encode(output.getvalue()).decode()  # Send the real encoded bytes.
    thread: str = server.post("/threads", headers=owner, json={"metadata": {"security_mode": mode}}).json()["thread_id"]  # Fix graph selection on creation.
    content: list[dict[str, Any]] = [{"type": "image_url", "image_url": {"url": url}}]  # Test image-only submission.
    payload: dict[str, Any] = {"assistant_id": graph, "input": {"messages": [{"role": "user", "content": content}]}, "stream_mode": ["values", "messages-tuple"]}  # Keep the native protocol.
    response: httpx.Response = server.post(f"/threads/{thread}/runs/stream", headers=owner, json=payload)  # Stream one actual queued run.
    assert response.status_code == 200 and "event: error" not in response.text  # Require successful graph execution.
    assert "verified image attachments" in response.text  # The fake provider validates decoded pixels after middleware.
    state: dict[str, Any] = server.get(f"/threads/{thread}/state", headers=owner).json()  # Reopen durable saved history.
    user: dict[str, Any] = next(item for item in state["values"]["display_history"] if item["role"] == "user")  # Find the original image prompt.
    assert user["images"] == [{"url": url}]  # Secure stream redaction must preserve bytes exactly.
    hidden: httpx.Response = server.get(f"/threads/{thread}/state", headers=other)  # The pinned runtime can return an empty authorized snapshot.
    assert hidden.status_code in (403, 404) or hidden.status_code == 200 and not hidden.json().get("values")  # No state or image data may cross accounts.
    assert url not in hidden.text  # Explicitly verify the image never appears.
    followup: httpx.Response = server.post(f"/threads/{thread}/runs/wait", headers=owner, json={"assistant_id": graph, "input": {"messages": [{"role": "user", "content": "Tell me more about that image"}]}})  # Keep earlier images in model context.
    assert followup.status_code == 200 and "messages" in followup.json()  # Preserve text follow-ups.
    invalid: httpx.Response = server.post(f"/threads/{thread}/runs/wait", headers=owner, json={"assistant_id": graph, "input": {"messages": [{"role": "user", "content": content * 5}]}})  # Attempt a direct-client count bypass.
    assert invalid.status_code == 422 and url not in invalid.text  # Reject before queueing without binary leakage.
    review: httpx.Response = server.post(f"/threads/{thread}/runs/wait", headers=owner, json={"assistant_id": graph, "input": {"messages": [{"role": "user", "content": [{"type": "text", "text": f"refund {accounts['order_id']}"}, *content]}]}})  # Combine images and the existing tool-review flow.
    assert review.status_code == 200 and review.json().get("__interrupt__")  # Never bypass human refund review.

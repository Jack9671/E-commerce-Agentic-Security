"""Make one bounded real image request using synthetic pixels."""  # Do not connect to any business database.
import base64  # Encode the shared synthetic fixture.
import json  # Report sanitized evidence only.
import os  # Select credentials without changing private files.
from pathlib import Path  # Resolve this checkout.
from dotenv import dotenv_values  # Read the privately stored provider credential.


def main() -> int:  # Verify vision through the actual production model adapter.
    backend: Path = Path(__file__).resolve().parents[2]  # Keep the helper in the backend workspace.
    key: str = str(dotenv_values(backend / ".env", interpolate=False).get("DEEPSEEK_API_KEY") or "")  # Read only the necessary secret.
    if not key:  # Stop rather than constructing an unauthenticated request.
        print(json.dumps({"passed": False, "reason": "missing provider configuration"}))  # Do not disclose credentials.
        return 1  # Preserve the verification failure.
    os.environ.update(DEEPSEEK_API_KEY=key, PYTHON_DOTENV_DISABLED="1", LANGSMITH_TRACING="false")  # Keep unrelated environment profiles unloaded.
    from langchain_core.messages import HumanMessage  # Use native message blocks.
    from agent._internal.model import ReplayableChatDeepSeek  # Exercise production serialization and validation.
    data: str = base64.b64encode((backend.parent / "frontend/agent_workspace/fixtures/red-square.png").read_bytes()).decode()  # Reuse the public red square.
    model = ReplayableChatDeepSeek(model="deepseek-flash", api_key=key, base_url="https://api.deepseek.com", max_retries=0, timeout=30, max_tokens=64, streaming=False, extra_body={"thinking": {"type": "disabled"}})  # Bound this check to one provider attempt.
    try:  # Suppress upstream request details if the provider fails.
        answer = model.invoke([HumanMessage(content=[{"type": "text", "text": "What color and shape is centered on the white background? Answer in five words or fewer."}, {"type": "image_url", "image_url": {"url": "data:image/png;base64," + data}}])])  # Make one real image request.
        text: str = str(answer.content).lower()  # Check the actual visible answer.
        passed: bool = "red" in text and "square" in text  # Require recognizable visual content.
        print(json.dumps({"passed": passed, "model": "deepseek-flash", "attempt_limit": 1, "recognized_red_square": passed, "synthetic_answer": text[:120], "usage": answer.usage_metadata}))  # Keep evidence free of image bytes and secrets.
        return 0 if passed else 1  # Distinguish provider success from recognition success.
    except Exception as error:  # Do not print a credential-bearing upstream exception.
        print(json.dumps({"passed": False, "failure_type": type(error).__name__, "attempt_limit": 1}))  # Report only safe failure metadata.
        return 1  # Do not claim live-provider support when the request fails.


if __name__ == "__main__":  # Allow explicit bounded execution only.
    raise SystemExit(main())  # Preserve this check's exit status.

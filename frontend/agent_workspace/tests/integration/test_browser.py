"""Launch real browser checks with the existing isolated LangHost server fixture."""  # Never select a cloud or ordinary seeded database.

import importlib.util  # Reuse the production-server fixture without copying its lifecycle.
import json  # Supply one explicit dynamic frontend origin.
import os  # Pass the temporary server address to Vite and Playwright.
from pathlib import Path  # Keep tooling and artifacts in their own workspaces.
import socket  # Allocate a free Vite port without disturbing a user server.
import subprocess  # Run the installed browser test runner.
from typing import Any  # Type pytest and HTTP fixture boundaries.
import pytest  # Integrate with the guarded backend database runner.

ROOT: Path = Path(__file__).resolve().parents[4]  # Locate this checkout from the frontend test workspace.
spec = importlib.util.spec_from_file_location("project_a_browser_server", ROOT / "backend/agent_workspace/tests/integration/test_agent_server.py")  # Reuse verified process cleanup and deterministic agent fixtures.
assert spec is not None and spec.loader is not None  # Require the checked-in fixture module.
module = importlib.util.module_from_spec(spec)  # Load fixture definitions only.
spec.loader.exec_module(module)  # Do not execute its test functions.
server = module.server  # Register the existing fixture with this test module.
pytestmark = pytest.mark.integration  # Require generated disposable databases.


@pytest.fixture  # Configure CORS before the backend fixture starts.
def frontend_origin(monkeypatch: Any) -> None:  # Select an unused loopback frontend port.
    with socket.socket() as listener:  # Do not reserve a fixed daily-development port.
        listener.bind(("127.0.0.1", 0))  # Let the operating system allocate a free port.
        port: int = listener.getsockname()[1]  # Capture the assigned port.
    monkeypatch.setenv("E2E_FRONTEND_PORT", str(port))  # Share it with the browser configuration.
    monkeypatch.setenv("CORS_CONFIG", json.dumps({"allow_origins": [f"http://127.0.0.1:{port}"]}))  # Test the actual server-wide CORS middleware.


@pytest.fixture  # Respect fixture ordering for dynamic-origin configuration.
def browser_backend(frontend_origin: None, server: Any) -> Any:  # Start the actual LangHost backend after setting CORS.
    return server  # The original fixture owns shutdown and cleanup.


def test_browser_flows(browser_backend: Any) -> None:  # Run real UI/API transactions with synthetic accounts.
    environment: dict[str, str] = dict(os.environ)  # Preserve installed Node and Python paths.
    environment["E2E_API_BASE_URL"] = str(browser_backend.base_url).rstrip("/")  # Use this test's owned loopback server only.
    if os.name == "nt":  # Respect the user's preferred installation drive.
        environment.setdefault("PLAYWRIGHT_BROWSERS_PATH", "D:/Tools/PlaywrightBrowsers")  # Reuse the explicitly installed test browser.
    command: list[str] = ["npm.cmd" if os.name == "nt" else "npm", "run", "test:e2e"]  # Playwright owns its temporary Vite process.
    if environment.get("E2E_GREP"):  # Allow a focused rerun after a particular failure.
        command.extend(["--", "--grep", environment["E2E_GREP"]])  # Filter test names without changing their real backend.
    result: subprocess.CompletedProcess[Any] = subprocess.run(command, cwd=ROOT / "frontend", env=environment, timeout=720)  # Keep the full browser run bounded.
    assert result.returncode == 0  # Preserve browser failures as integration failures.

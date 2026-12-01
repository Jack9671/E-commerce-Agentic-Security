"""Verify CORS on the actual LangHost server, including protected and failed requests."""  # Do not substitute a standalone FastAPI middleware stack.

import json  # Supply exact synthetic deployment origins.
from typing import Any  # Type fixture boundaries.
import pytest  # Reuse the disposable server lifecycle.
from test_agent_server import server  # Register the existing production-server fixture.
from traditional_database.connection import connect_database  # Inject a failure only in the disposable database.

pytestmark = pytest.mark.integration  # Require loopback test databases.
ORIGIN: str = "https://project-a-test.vercel.app"  # Use a non-secret representative frontend origin.


@pytest.fixture  # Configure the policy before starting the server.
def cors_server(monkeypatch: Any, request: Any) -> Any:  # Keep origins independent of local user configuration.
    monkeypatch.setenv("CORS_CONFIG", json.dumps({"allow_origins": [ORIGIN]}))  # Allow one exact frontend origin.
    return request.getfixturevalue("server")  # The existing fixture owns process cleanup.


def test_real_server_cors_and_errors(cors_server: Any) -> None:  # Exercise the outer server middleware end to end.
    headers: dict[str, str] = {"Origin": ORIGIN, "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "authorization,content-type"}  # Match a browser's JSON/bearer preflight.
    preflight: Any = cors_server.options("/api/orders", headers=headers)  # Run through LangHost's actual middleware stack.
    assert preflight.status_code == 200 and preflight.headers["access-control-allow-origin"] == ORIGIN  # Admit the configured Vercel frontend.
    reconnect: Any = cors_server.options("/threads/00000000-0000-0000-0000-000000000000/runs/00000000-0000-0000-0000-000000000000/stream", headers={**headers, "Access-Control-Request-Method": "GET", "Access-Control-Request-Headers": "authorization,last-event-id,x-langgraph-sdk-user-agent"})  # Match the official client's stream rejoin headers.
    assert reconnect.status_code == 200 and "last-event-id" in reconnect.headers["access-control-allow-headers"].lower()  # Preserve exact-origin native streaming access.
    denied: Any = cors_server.options("/api/orders", headers={**headers, "Origin": "https://unrelated.vercel.app"})  # Try a different Vercel project.
    assert denied.status_code == 400 and "access-control-allow-origin" not in denied.headers  # Do not grant broad preview access.
    unauthorized: Any = cors_server.get("/api/auth/me", headers={"Origin": ORIGIN})  # Return a normal authentication failure.
    assert unauthorized.status_code == 401 and unauthorized.headers["access-control-allow-origin"] == ORIGIN  # Let the frontend read protected-route errors.
    with connect_database() as connection:  # Fail a registration write after account insertion.
        connection.execute("CREATE FUNCTION fail_http_wallet() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'injected failure'; END $$; CREATE TRIGGER fail_http_wallet BEFORE INSERT ON public.customer FOR EACH ROW EXECUTE FUNCTION fail_http_wallet()")  # Never modify ordinary local or cloud data.
    failed: Any = cors_server.post("/api/auth/customer/register", headers={"Origin": ORIGIN}, json={"name": "HTTP test", "email": "http-test@example.com", "password": "SyntheticPassword42!"})  # Exercise the real service error handler.
    assert failed.status_code == 503 and failed.headers["access-control-allow-origin"] == ORIGIN  # Preserve CORS headers on failures too.
    assert failed.json()["detail"]["code"] == "database_unavailable" and "injected" not in failed.text  # Keep error contents sanitized.

"""Exercise reverse geocoding without real credentials, databases, or quota use."""  # Keep fixtures synthetic.

import logging  # Verify credential-bearing provider requests are not logged.
from typing import Any  # Type pytest fixture adapters.
import httpx  # Emulate the provider and application HTTP boundaries.
import pytest  # Cover validation and provider failure categories.
from agent_services import geocoding  # Exercise the owning service directly.
from agent_services.errors import ServiceError  # Assert safe domain errors.

POSITION = geocoding.ReverseLocationRequest(latitude=21.0285, longitude=105.8542)  # Use one public synthetic location.


@pytest.fixture  # Replace only outbound transport while retaining HTTPX logging and parsing.
def provider(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:  # Control provider behavior per scenario.
    state: dict[str, Any] = {"status": 200, "payload": {"results": [{"formatted": "  Hoàn Kiếm,\n Hanoi, Vietnam ", "result_type": "district", "distance": 12.5}]}, "calls": 0}  # Preserve Unicode and normalize whitespace.
    original: type[httpx.AsyncClient] = httpx.AsyncClient  # Keep the real client for mock transport.
    def respond(request: httpx.Request) -> httpx.Response:  # Check the outbound contract without real network access.
        state["calls"] += 1  # Detect accidental retries.
        assert request.url.host == "api.geoapify.com" and request.url.path == "/v1/geocode/reverse"  # Keep the endpoint fixed.
        assert request.url.params["apiKey"] == "synthetic-provider-secret"  # Never use operator credentials in tests.
        assert request.url.params["format"] == "json" and request.url.params["limit"] == "1" and request.url.params["lang"] == "en"  # Request only the required address.
        assert request.extensions["timeout"]["read"] == 5.0  # Preserve the bounded request budget.
        if state.get("error"):  # Emulate transport errors without an upstream URL leak.
            raise state["error"]("synthetic-provider-secret", request=request)  # Ensure exception text is sanitized.
        return httpx.Response(state["status"], json=state["payload"])  # Exercise real JSON parsing.
    monkeypatch.setenv("GEOAPIFY_API_KEY", "synthetic-provider-secret")  # Keep configuration deterministic.
    monkeypatch.setattr(geocoding.httpx, "AsyncClient", lambda **kwargs: original(transport=httpx.MockTransport(respond), **kwargs))  # Disable all real provider access.
    return state  # Let each test choose one response.


@pytest.mark.asyncio  # Run the actual asynchronous provider adapter.
async def test_normalized_address_and_private_logging(provider: dict[str, Any], caplog: Any) -> None:  # Keep address precision and logging separate.
    with caplog.at_level(logging.INFO, logger="httpx"):  # HTTPX normally includes its full URL in this log.
        result = await geocoding.reverse_location(POSITION)  # Resolve one position.
    assert result.address == "Hoàn Kiếm, Hanoi, Vietnam" and result.result_type == "district" and result.distance_metres == 12.5  # Preserve supplied fields only.
    assert provider["calls"] == 1 and "synthetic-provider-secret" not in caplog.text and "105.8542" not in caplog.text  # Avoid retries and sensitive request lines.


@pytest.mark.asyncio  # Distinguish provider failure types for Settings fallback.
@pytest.mark.parametrize("status,code", [(401, "location_provider_authorization"), (403, "location_provider_authorization"), (429, "location_provider_rate_limit"), (500, "location_provider_unavailable"), (302, "location_provider_unavailable")])  # Redirects must not leak the key to another host.
async def test_provider_status(provider: dict[str, Any], status: int, code: str) -> None:  # Keep upstream details private.
    provider.update(status=status, payload={"secret": "synthetic-provider-secret"})  # Supply a body that must never reach callers.
    with pytest.raises(ServiceError) as failure:  # Preserve the application error contract.
        await geocoding.reverse_location(POSITION)  # Do not automatically retry.
    assert failure.value.code == code and "synthetic-provider-secret" not in str(failure.value) and provider["calls"] == 1  # Report the real cause safely.


@pytest.mark.asyncio  # Validate transport sanitization.
@pytest.mark.parametrize("error,code", [(httpx.ReadTimeout, "location_lookup_timeout"), (httpx.ConnectError, "location_provider_unavailable")])  # Keep timeouts distinct.
async def test_transport_failure(provider: dict[str, Any], error: type[httpx.RequestError], code: str) -> None:  # Prevent exception text escaping.
    provider["error"] = error  # Inject the selected transport failure.
    with pytest.raises(ServiceError) as failure:  # Sanitize before HTTP handling.
        await geocoding.reverse_location(POSITION)  # Make exactly one attempt.
    assert failure.value.code == code and "synthetic-provider-secret" not in str(failure.value) and provider["calls"] == 1  # Retain safe fallback information.


@pytest.mark.asyncio  # Reject unusable upstream shapes.
@pytest.mark.parametrize("payload,code", [({}, "location_provider_response"), ({"results": []}, "location_no_result"), ({"results": [None]}, "location_provider_response"), ({"results": [{"formatted": " "}]}, "location_provider_response")])  # Never invent an address.
async def test_unusable_result(provider: dict[str, Any], payload: object, code: str) -> None:  # Distinguish valid empty results.
    provider["payload"] = payload  # Emulate the provider response.
    with pytest.raises(ServiceError) as failure:  # Use the standard error envelope.
        await geocoding.reverse_location(POSITION)  # Parse without exposing the payload.
    assert failure.value.code == code  # Preserve the precise failure category.


@pytest.mark.asyncio  # Configuration remains optional for other Optimaval features.
async def test_missing_configuration(monkeypatch: pytest.MonkeyPatch) -> None:  # Never read private environment files here.
    monkeypatch.delenv("GEOAPIFY_API_KEY", raising=False)  # Select the missing-key case explicitly.
    with pytest.raises(ServiceError, match="not configured") as failure:  # Fail before making any network request.
        await geocoding.reverse_location(POSITION)  # Keep chat's coordinates fallback available.
    assert failure.value.code == "location_not_configured"  # Avoid conflating configuration with a quota issue.


@pytest.mark.asyncio  # Check route authentication and validation without database access.
async def test_route_boundary(monkeypatch: pytest.MonkeyPatch) -> None:  # Verify customer and seller compatibility.
    from agent_api.app import app  # Import only the owning team's custom application.
    from agent_api.dependencies import current_account  # Override identity after testing anonymous access.
    from agent_api import optimaval  # Patch the endpoint's service facade.
    from agent_services.authentication import Account  # Use authoritative identity-shaped fixtures.
    calls: list = []  # Detect provider access before successful validation.
    async def resolve(position: geocoding.ReverseLocationRequest) -> geocoding.ReverseLocationResponse:  # Keep endpoint checks independent of the provider.
        calls.append(position)  # Count validated requests only.
        return geocoding.ReverseLocationResponse(address="Hanoi, Vietnam")  # Optional precision fields may be absent.
    monkeypatch.setattr(optimaval, "reverse_location", resolve)  # Never start a graph or provider.
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:  # Avoid running startup or connecting databases.
        assert (await client.post("/api/optimaval/location/reverse", json=POSITION.model_dump())).status_code == 401  # Guests cannot consume quota.
        try:  # Release dependency overrides even after a failed assertion.
            for role in ("customer", "seller"):  # Both account types share the feature.
                app.dependency_overrides[current_account] = lambda: Account(account_id=1, name="Synthetic", email="test@example.com", role=role)  # Never accept identity from the body.
                response = await client.post("/api/optimaval/location/reverse", json=POSITION.model_dump())  # Make an authenticated synthetic lookup.
                assert response.status_code == 200 and response.headers["Cache-Control"] == "no-store" and response.json()["address"] == "Hanoi, Vietnam"  # Publish the normalized contract without caching.
            for body in ({"latitude": 91, "longitude": 0}, {"latitude": 0, "longitude": -181}, {"latitude": "NaN", "longitude": 0}, {"latitude": "Infinity", "longitude": 0}, {**POSITION.model_dump(), "account_id": 2}):  # Reject nonfinite, out-of-range, and identity overrides.
                assert (await client.post("/api/optimaval/location/reverse", json=body)).status_code == 422  # Do not call the provider for invalid bodies.
            assert len(calls) == 2  # Only the two authenticated valid lookups reach the service.
        finally:  # Avoid contaminating other package tests.
            app.dependency_overrides.pop(current_account, None)  # Restore real authentication.

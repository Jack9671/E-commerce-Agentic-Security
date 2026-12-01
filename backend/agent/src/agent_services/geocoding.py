"""Resolve explicitly shared device coordinates without retaining location data."""  # Own provider access in the agent package.

import math  # Reject malformed provider distances.
import logging  # Suppress credential-bearing provider request lines.
import os  # Keep credentials on the server.
import httpx  # Bound asynchronous provider requests.
from pydantic import BaseModel, ConfigDict, Field  # Validate the public coordinate contract.
from agent_services.errors import ServiceError  # Publish only safe application errors.


class _PrivateLocationLogFilter(logging.Filter):  # HTTPX otherwise logs query credentials at INFO level.
    def filter(self, record: logging.LogRecord) -> bool:  # Leave unrelated HTTP requests unchanged.
        arguments: tuple[object, ...] = record.args if isinstance(record.args, tuple) else ()  # HTTPX passes the request URL as a positional argument.
        return not any(isinstance(value, httpx.URL) and value.host == "api.geoapify.com" for value in arguments)  # Do not log provider keys or precise coordinates.


logging.getLogger("httpx").addFilter(_PrivateLocationLogFilter())  # Apply privacy filtering before any provider request.


class ReverseLocationRequest(BaseModel):  # Never accept caller-supplied account identity.
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)  # Reject undeclared fields and nonfinite coordinates.
    latitude: float = Field(ge=-90, le=90)  # Validate latitude before provider access.
    longitude: float = Field(ge=-180, le=180)  # Validate longitude before provider access.


class ReverseLocationResponse(BaseModel):  # Return a small provider-independent result.
    address: str  # Describe a nearby mapped address, not a verified device address.
    result_type: str | None = None  # Preserve the provider's available precision.
    distance_metres: float | None = None  # Preserve distance to the mapped result when available.


async def reverse_location(position: ReverseLocationRequest) -> ReverseLocationResponse:  # Perform exactly one nonpersistent lookup.
    key: str = os.environ.get("GEOAPIFY_API_KEY", "").strip()  # Never send credentials to the frontend.
    if not key:  # Leave the rest of Optimaval usable without a configured provider.
        raise ServiceError(503, "location_not_configured", "Readable location is not configured. Device coordinates are still available.")  # Omit private configuration.
    try:  # Translate provider errors before they reach HTTP logging or the browser.
        async with httpx.AsyncClient(timeout=5.0, follow_redirects=False) as client:  # Close resources on success, error, and cancellation.
            response: httpx.Response = await client.get("https://api.geoapify.com/v1/geocode/reverse", params={"lat": position.latitude, "lon": position.longitude, "format": "json", "limit": 1, "lang": "en", "apiKey": key})  # Use a fixed provider and no retries.
    except httpx.TimeoutException:  # Distinguish a bounded provider timeout from browser acquisition.
        raise ServiceError(504, "location_lookup_timeout", "Address lookup timed out. Device coordinates are still available.") from None  # Never expose exception URLs.
    except httpx.RequestError:  # Hide DNS, connection, and transport details.
        raise ServiceError(503, "location_provider_unavailable", "The address service is unavailable. Device coordinates are still available.") from None  # Keep coordinates as fallback.
    if response.status_code in (401, 403):  # Explain a provider credential failure separately.
        raise ServiceError(503, "location_provider_authorization", "The address service could not authorize this application. Device coordinates are still available.")  # Do not echo provider bodies.
    if response.status_code == 429:  # Do not mislabel browser failures as quotas.
        raise ServiceError(503, "location_provider_rate_limit", "The address service has reached its request limit. Device coordinates are still available.")  # Do not retry automatically.
    if response.status_code != 200:  # Treat other upstream errors as service unavailability.
        raise ServiceError(503, "location_provider_unavailable", "The address service is unavailable. Device coordinates are still available.")  # Preserve the existing safe envelope.
    try:  # Validate only the documented fields that this application uses.
        payload: object = response.json()  # Decode without exposing the response in errors.
        if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):  # Require the documented JSON result container.
            raise ValueError  # Map malformed results consistently below.
        results: list[object] = payload["results"]  # Keep only the first requested result.
        if not results:  # A valid empty result differs from malformed data.
            raise ServiceError(404, "location_no_result", "No readable address was found. Device coordinates are still available.")  # Avoid inventing missing address components.
        result: object = results[0]  # Do not pass raw provider data to callers.
        if not isinstance(result, dict) or not isinstance(result.get("formatted"), str):  # Require a readable address from the provider.
            raise ValueError  # Reject broken result shapes.
        address: str = " ".join(result["formatted"].split())[:500]  # Normalize spacing and bound native context size.
        if not address:  # Empty formatted text cannot identify a place.
            raise ValueError  # Use the malformed-response category.
        result_type: object = result.get("result_type")  # Missing precision is permitted.
        distance: object = result.get("distance")  # Missing mapped-result distance is permitted.
        valid_distance: float | None = float(distance) if isinstance(distance, (float, int)) and not isinstance(distance, bool) and math.isfinite(distance) and distance >= 0 else None  # Never confuse mapped distance with device accuracy.
        return ReverseLocationResponse(address=address, result_type=result_type[:40] if isinstance(result_type, str) else None, distance_metres=valid_distance)  # Publish normalized fields only.
    except (ValueError, TypeError, OverflowError):  # Keep provider parsing details private.
        raise ServiceError(502, "location_provider_response", "The address service returned an unreadable result. Device coordinates are still available.") from None  # Do not leak response content.

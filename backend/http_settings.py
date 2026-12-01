"""Configure one outer CORS policy before LangHost imports its server."""  # Never add competing middleware around individual routes.

import json  # Parse the runtime's supported JSON setting.
import os  # Preserve explicit deployment configuration.
from urllib.parse import urlsplit  # Validate exact origins rather than broad wildcard patterns.

LOCAL_ORIGINS: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:4173", "http://127.0.0.1:4173", "https://smith.langchain.com"]  # Support local Vite, preview, and existing Studio usage.


def configure_cors() -> None:  # Run before the runtime constructs its middleware stack.
    supplied: str | None = os.environ.get("CORS_CONFIG")  # Read only the explicitly selected profile.
    policy: dict[str, object] = json.loads(supplied) if supplied else {"allow_origins": LOCAL_ORIGINS}  # Default to exact development origins.
    origins: object = policy.get("allow_origins", [])  # Require an explicit list for deployment overrides.
    if not isinstance(origins, list) or any(not isinstance(origin, str) or "*" in origin or urlsplit(origin).scheme not in {"http", "https"} or not urlsplit(origin).netloc or urlsplit(origin).path or urlsplit(origin).query or urlsplit(origin).fragment for origin in origins):  # Reject wildcard domains and non-origin URLs.
        raise ValueError("CORS_CONFIG.allow_origins must contain exact HTTP/HTTPS origins without paths or wildcards.")  # Never print supplied configuration.
    if policy.get("allow_origin_regex"):  # Keep preview access explicitly enumerated.
        raise ValueError("Use explicit CORS origins instead of allow_origin_regex.")  # Avoid admitting unrelated Vercel projects.
    policy.update(allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"], allow_headers=["Authorization", "Content-Type", "Accept", "Last-Event-ID", "x-langgraph-sdk-user-agent"], allow_credentials=False, expose_headers=["x-pagination-total", "x-pagination-next", "content-location", "location"])  # Support bearer-authenticated resumable streams without cookies.
    os.environ["CORS_CONFIG"] = json.dumps(policy)  # Use LangHost's supported server-wide middleware configuration.

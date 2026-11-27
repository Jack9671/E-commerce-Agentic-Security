"""Load local settings without overriding deployment environment variables."""  # Keep configuration in one place.

from pathlib import Path  # Resolve the source-local environment file.
from dotenv import load_dotenv  # Read optional local development settings.


def load_local_settings() -> None:  # Support source checkouts and deployed process settings.
    load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)  # Prefer already supplied environment variables.


load_local_settings()  # Configure clients before any service or model is constructed.

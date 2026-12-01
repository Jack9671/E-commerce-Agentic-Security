"""Load local settings without overriding deployment environment variables."""  # Keep configuration in one place.

from pathlib import Path  # Resolve the source-local environment file.
import os  # Select a local file explicitly without falling back to production credentials.
from dotenv import load_dotenv  # Read optional local development settings.


def load_local_settings() -> None:  # Support source checkouts and deployed process settings.
    if os.environ.get("PYTHON_DOTENV_DISABLED", "").lower() in {"1", "true"}:  # Support hermetic tests and deployed process settings.
        return  # Never read a local file in an environment-only process.
    selected: str | None = os.environ.get("PROJECT_A_ENV_FILE")  # Resolve an explicitly selected local configuration.
    path: Path = Path(selected).resolve() if selected else Path(__file__).resolve().parents[2] / ".env"  # Retain the existing direct-caller default.
    if selected and not path.is_file():  # A typo must not select the existing Supabase configuration.
        raise FileNotFoundError("The selected PROJECT_A_ENV_FILE does not exist.")  # Omit credentials and file contents.
    load_dotenv(path, override=False, interpolate=False)  # Prefer supplied variables and preserve dollar signs in secrets.


load_local_settings()  # Configure clients before any service or model is constructed.

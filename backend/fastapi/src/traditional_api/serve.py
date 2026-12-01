"""Run the traditional API independently of LangHost and provider packages."""  # Use port 8000 by default.
import argparse  # Select an explicit local configuration.
import os  # Configure before importing application services.
from pathlib import Path  # Resolve environment files.
from dotenv import dotenv_values  # Keep secret values out of command arguments.


def main() -> None:  # Start only the traditional API.
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)  # Document the standalone interface.
    parser.add_argument("--env-file", type=Path)  # Require deliberate file selection.
    parser.add_argument("--port", type=int, default=8000)  # Keep agent and combined ports available.
    parser.add_argument("--reload", action="store_true")  # Support local code iteration.
    arguments: argparse.Namespace = parser.parse_args()  # Read options once.
    if arguments.env_file is not None:  # Never fall back from an explicitly missing file.
        if not arguments.env_file.is_file():  # Check before loading or connecting.
            parser.error("The selected environment file does not exist.")  # Exclude file contents.
        os.environ.update({key: value for key, value in dotenv_values(arguments.env_file, interpolate=False).items() if value is not None})  # Select exactly this profile.
    os.environ["PYTHON_DOTENV_DISABLED"] = "1"  # Avoid another implicit configuration file.
    from traditional_services.prerequisites import validate_business_schema  # Import only this team's implementation.
    from traditional_database.connection import close_database_pools  # Release preflight connections.
    try:  # Refuse a missing schema without initializing or repairing it.
        validate_business_schema()  # Read schema metadata only.
    finally:  # The serving process owns its own pool.
        close_database_pools()  # Avoid a retained reload-parent pool.
    import uvicorn  # Traditional development does not require LangHost.
    uvicorn.run("traditional_api.app:app", host="127.0.0.1", port=arguments.port, reload=arguments.reload, reload_dirs=[str(Path(__file__).resolve().parents[1])] if arguments.reload else None)  # Watch only traditional source during standalone development.


if __name__ == "__main__":  # Support module execution.
    main()  # Start this team only.

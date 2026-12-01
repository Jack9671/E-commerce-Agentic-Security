"""Start the same LangHost application locally and in the deployment image."""  # Keep server selection explicit.

import argparse  # Parse the small deployment interface.
import os  # Set process configuration before importing any clients.
import sys  # Select the Windows event loop required by asynchronous Psycopg.
from functools import wraps  # Preserve Uvicorn's option signature for the upstream CLI.
from pathlib import Path  # Resolve configuration from the package root.
from urllib.parse import unquote, urlsplit  # Validate local targets and distinguish remote project identities.
from unittest.mock import patch  # Scope the published CLI entrypoint compatibility bridge.
from typing import Any  # Forward server options without changing their values.
from dotenv import dotenv_values  # Read the chosen file without loading the existing .env.
from http_settings import configure_cors  # Configure the real server's outer middleware once.

SOURCE: Path = Path(__file__).resolve().parent  # Locate langgraph.json in the checkout or image.
LOCAL_BUSINESS: str = "project_a_local"  # Identify the disposable business database.
LOCAL_CONVERSATIONS: str = "project_a_conversations_local"  # Separate the conflicting store tables.


def reload_exclusions(roots: list[Path]) -> list[str]:  # Exclude directories using Uvicorn's actual directory-filter contract.
    ignored: set[str] = {"agent_workspace", ".pip-cache", "__pycache__", ".pytest_cache", ".langgraph_api", "build", "dist"}  # Keep developer tools and generated files outside reload.
    exclusions: list[str] = ["*.egg-info"]  # Ignore ordinary metadata filenames too.
    for root in roots:  # Inspect only the backend and team directory entries, never recursive environments.
        for child in root.iterdir():  # Resolve existing directories so nested changes are excluded reliably.
            if child.is_dir() and (child.name in ignored or child.name.startswith(".venv") or child.name.endswith(".egg-info")):
                exclusions.append(str(child.resolve()))  # Uvicorn compares every changed file's parents against these paths.
    return exclusions  # Keep this client-free helper usable in isolated checks.


def local_environment(path: Path) -> dict[str, str]:  # Validate every database target before installing settings.
    if not path.is_file():  # Never fall back to a different environment file.
        raise FileNotFoundError("Create the local configuration with local_deployment.py configure first.")  # Give an actionable error.
    values: dict[str, str] = {key: value for key, value in dotenv_values(path, interpolate=False).items() if value is not None}  # Preserve literal secret characters.
    conversation = urlsplit(values.get("DATABASE_URI", ""))  # Inspect without printing credentials.
    redis = urlsplit(values.get("REDIS_URI", ""))  # Require local coordination too.
    if not (values.get("POSTGRES_HOST") == "127.0.0.1" and values.get("POSTGRES_DB") == LOCAL_BUSINESS and values.get("AGENT_DATA_DB") == LOCAL_BUSINESS and values.get("PROJECT_A_DISPOSABLE_DB") == LOCAL_BUSINESS and conversation.hostname == "127.0.0.1" and conversation.path == "/" + LOCAL_CONVERSATIONS and redis.hostname == "127.0.0.1"):
        raise ValueError("Local commands require the marked loopback business, memory, conversation, and Redis targets.")  # Fail closed before connecting.
    return values  # Return only explicitly selected settings.


def configure_environment(path: Path, local: bool) -> None:  # Configure clients before importing LangHost or application modules.
    if local:  # Overwrite inherited production database settings with the validated local file.
        values: dict[str, str] = local_environment(path)  # Check all targets before any process mutation.
        for key in tuple(os.environ):  # Remove stale database choices absent from the local file.
            if key.startswith(("POSTGRES_", "APP_", "PG")) or key in {"DATABASE_URI", "REDIS_URI", "AGENT_DATA_DB", "CORS_CONFIG", "CORS_ALLOW_ORIGINS"}:
                os.environ.pop(key)  # Prevent accidental mixing of remote and local configuration.
        os.environ.update(values)  # Use the generated local identities consistently.
        os.environ["PYTHON_DOTENV_DISABLED"] = "1"  # Prevent LangHost from also loading the existing .env.
    else:  # Deployment settings come from the process or a deliberately selected operator file.
        if os.environ.get("PROJECT_A_ENV_FILE") and path.is_file():  # Read only a deliberately selected operator file.
            values = {key: value for key, value in dotenv_values(path, interpolate=False).items() if value is not None}  # Avoid expanding dollar signs in credentials.
            for key, value in values.items():  # Preserve injected deployment settings.
                os.environ.setdefault(key, value)  # Keep environment precedence explicit.
        elif os.environ.get("PROJECT_A_ENV_FILE"):  # An explicit missing file is always an error.
            raise FileNotFoundError("The selected PROJECT_A_ENV_FILE does not exist.")  # Do not silently switch profiles.
        os.environ["PYTHON_DOTENV_DISABLED"] = "1"  # Never load a developer .env implicitly.
    os.environ["LANGGRAPH_RUNTIME_EDITION"] = "pg"  # Select persistence independently of installed development runtimes.
    configure_cors()  # Apply exact allowed origins before importing the server.
    conversation = urlsplit(os.environ.get("DATABASE_URI", ""))  # Detect a store-table collision before runtime migrations.
    business: tuple[str | None, int, str | None, str | None] = (os.environ.get("POSTGRES_HOST"), int(os.environ.get("POSTGRES_PORT", "5432")), os.environ.get("POSTGRES_USER"), os.environ.get("POSTGRES_DB"))  # Include the Supabase project-qualified username.
    target: tuple[str | None, int, str, str] = (conversation.hostname, conversation.port or 5432, unquote(conversation.username or ""), unquote(conversation.path.lstrip("/")))  # Normalize without displaying credentials.
    if business[0] and business == target:  # A single default schema cannot contain both meanings of public.store.
        raise ValueError("Conversation storage must use a separate database or Supabase project from business storage.")  # Fail before migrations or model construction.


def main() -> None:  # Serve both environments through one tested command.
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)  # Document startup flags.
    parser.add_argument("--local", action="store_true", help="Use validated disposable loopback databases.")  # Make local isolation explicit.
    parser.add_argument("--env-file", type=Path, help="Explicit local or operator configuration file.")  # Avoid ambiguous working-directory defaults.
    parser.add_argument("--port", type=int, help="Override PORT; local default is 2024.")  # Support local container checks.
    parser.add_argument("--reload", action="store_true", help="Reload Python code during local development.")  # Keep production reload disabled.
    parser.add_argument("--migrate", action="store_true", help="Apply conversation Alembic migrations, then exit.")  # Support Render free without a pre-deploy job.
    parser.add_argument("--config", type=Path, default=SOURCE / "langgraph.json", help="Agent Server configuration.")  # Support isolated test fixtures without changing production configuration.
    args: argparse.Namespace = parser.parse_args()  # Read user choices once.
    path: Path = (args.env_file or Path(os.environ.get("PROJECT_A_ENV_FILE", str(SOURCE / ".env.local")))).resolve()  # Anchor local configuration to the backend root.
    if args.env_file is not None:  # Make a missing explicit file fail in both modes.
        os.environ["PROJECT_A_ENV_FILE"] = str(path)  # Share selection with the settings loader.
    configure_environment(path, args.local)  # Load settings before configured clients exist.
    configuration: Path = args.config.resolve()  # Anchor relative application paths to their configuration file.
    os.chdir(configuration.parent)  # Resolve graph, authentication, and custom app paths consistently.
    if args.migrate:  # Perform only the operator-requested conversation migration.
        from langgraph_runtime_pg.migrate import upgrade_head  # Import only the selected PostgreSQL runtime.
        upgrade_head(os.environ["DATABASE_URI"])  # Never infer the conversation database from business credentials.
        print("Conversation Alembic migrations completed.")  # Exclude connection strings.
        return  # Do not start the server after a migration.
    if args.reload and not args.local:  # Keep the deployment process predictable.
        parser.error("--reload requires --local.")  # Reject accidental production reload.
    from traditional_api import bootstrap as traditional_bootstrap  # Use the team's public startup contract only.
    from agent_api import bootstrap as agent_bootstrap  # Keep agent validation independently owned.
    traditional_bootstrap.preflight()  # Validate the selected business schema without changing it.
    agent_bootstrap.preflight()  # Let each package release its own inspection resources.
    from langhost.cli import cli  # Import after environment selection.
    port: int = args.port or int(os.environ.get("PORT", "2024" if args.local else "10000"))  # Honor Render's assigned port.
    command: list[str] = ["serve", "--config", str(configuration), "--host", "127.0.0.1" if args.local else "0.0.0.0", "--port", str(port), "--workers", "1", "--no-browser"]  # Use one worker for process-owned memory jobs.
    if args.reload:  # Enable reload only for direct local development.
        command.append("--reload")  # Keep the deployment image command identical otherwise.
    import uvicorn  # Patch only the published CLI's ASGI import target.
    original_run = uvicorn.run  # Preserve all normal CLI options.
    @wraps(original_run)  # Keep inspect.signature compatible with the upstream option filter.
    def run(application: Any, *arguments: Any, **options: Any) -> Any:  # Forward the CLI's ordinary Uvicorn call.
        if application == "langgraph_api.server:app":  # Fix only this pinned server entrypoint.
            application = "agent_api.langhost_app:app"  # Bypass request store access during the lifespan handshake.
            options["lifespan"] = "on"  # Startup failures must fail the process instead of silently disabling startup.
            if args.reload:  # Package composition changes the default working directory.
                team_sources: list[Path] = [Path(agent_bootstrap.__file__).parents[1], Path(traditional_bootstrap.__file__).parents[1]]  # Locate each source root through its public bootstrap.
                options["reload_dirs"] = [str(SOURCE), *(str(path) for path in team_sources)]  # Watch shared startup files and both team sources.
                options["reload_excludes"] = reload_exclusions([SOURCE, *team_sources, *(path.parent for path in team_sources)])  # Ignore nested environment, workspace, and generated changes.
            if sys.platform == "win32":  # Psycopg async connections cannot run on Windows' default Proactor loop.
                options["loop"] = "asyncio:SelectorEventLoop"  # Use Uvicorn's supported custom loop factory, including reload children.
        return original_run(application, *arguments, **options)  # Let Uvicorn own signals and graceful shutdown.
    with patch.object(uvicorn, "run", run):  # Avoid modifying installed packages or global files.
        cli.main(args=command, prog_name="langhost")  # Execute the real LangHost command with the narrow bridge.


if __name__ == "__main__":  # Support python serve.py from the backend directory.
    main()  # Start the selected deployment operation.

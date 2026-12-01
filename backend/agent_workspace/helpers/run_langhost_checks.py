"""Run existing regression tests through LangHost using throwaway Docker databases."""  # Never read Supabase credentials.

import os  # Configure child tests explicitly.
from pathlib import Path  # Resolve this checkout.
import secrets  # Allocate unique disposable databases.
import subprocess  # Run pytest in the chosen environment.
import sys  # Preserve the isolated Python interpreter.
import psycopg  # Create and remove only marked test databases.
from psycopg import sql  # Quote generated identifiers.
from psycopg.conninfo import make_conninfo  # Keep local credentials out of the command line.
from local_deployment import BACKEND, ENV, local_environment  # Reuse the guarded loopback profile.


def main() -> int:  # Run against an already healthy local Compose stack.
    values: dict[str, str] = local_environment(ENV)  # Reject remote database profiles before connecting.
    suffix: str = secrets.token_hex(6)  # Avoid collisions with ordinary local development.
    business: str = "project_a_test_" + suffix  # Satisfy the existing test database guard.
    conversation: str = "project_a_test_conversations_" + suffix  # Separate Agent Server's store table.
    info: str = make_conninfo(host="127.0.0.1", port=values["POSTGRES_PORT"], dbname="postgres", user=values["POSTGRES_USER"], password=values["POSTGRES_PASSWORD"], sslmode="disable")  # Select this stack's maintenance database.
    with psycopg.connect(info, autocommit=True) as admin:  # Manage only unique test database names.
        try:  # Clean up databases even after a regression failure.
            for name in (business, conversation):  # Keep application and runtime storage distinct.
                admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))  # Create empty disposable state.
            environment: dict[str, str] = dict(os.environ)  # Preserve executable paths.
            environment.update(values)  # Replace inherited database credentials with local settings.
            environment.update(POSTGRES_DB=business, AGENT_DATA_DB=business, PROJECT_A_DISPOSABLE_DB=business, DATABASE_URI=f"postgresql+asyncpg://{values['POSTGRES_USER']}:{values['POSTGRES_PASSWORD']}@127.0.0.1:{values['POSTGRES_PORT']}/{conversation}?sslmode=disable", REDIS_URI="redis://127.0.0.1:16379/15", PROJECT_A_SERVER_DRIVER="langhost", PYTHON_DOTENV_DISABLED="1", LANGSMITH_TRACING="false", PYTHONUTF8="1", PYTHONIOENCODING="utf-8", DEEPSEEK_API_KEY="test-placeholder", OPENAI_API_KEY="test-placeholder")  # Use deterministic providers and a separate Redis logical database.
            environment["GEOAPIFY_API_KEY"] = ""  # Automated runs never consume the private profile's live geocoding quota.
            return subprocess.run([sys.executable, "-m", "pytest", "-c", str(BACKEND / "pyproject.toml"), "-q", *sys.argv[1:]], cwd=BACKEND, env=environment).returncode  # Reuse all existing transaction and middleware tests.
        finally:  # Remove only this run's generated test databases.
            for name in (business, conversation):  # Never drop the ordinary local seed databases.
                if not name.startswith("project_a_test_"):  # Recheck the destructive-operation boundary.
                    raise RuntimeError("Refusing to remove an unmarked database.")  # Fail closed.
                admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name)))  # Disconnect only this run's disposable sessions.


if __name__ == "__main__":  # Allow direct PowerShell execution.
    raise SystemExit(main())  # Preserve pytest's result.

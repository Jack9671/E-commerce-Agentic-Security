"""Run backend checks against a temporary, password-protected local PostgreSQL cluster."""  # Never use application database credentials.

import os  # Supply temporary settings to child processes only.
from pathlib import Path  # Keep generated state inside the ignored artifact directory.
import secrets  # Generate one-time test credentials.
import shutil  # Find PostgreSQL tools and clean verified temporary paths.
import socket  # Select an unused loopback port.
import subprocess  # Start local PostgreSQL without a visible window.
import sys  # Reuse the selected project interpreter.
import tempfile  # Allocate a fresh cluster for every check run.
import psycopg  # Create the disposable test database.
from psycopg import sql  # Quote generated identifiers.
from psycopg.conninfo import make_conninfo  # Construct a credential-safe connection string.


def main() -> int:  # Run checks without touching external services.
    workspace: Path = Path(__file__).resolve().parents[1]  # Locate the backend agent workspace.
    artifacts: Path = (workspace / "artifacts").resolve()  # Resolve the allowed disposable-output root.
    artifacts.mkdir(parents=True, exist_ok=True)  # Create ignored output storage on D:.
    cluster: Path = Path(tempfile.mkdtemp(prefix="postgres-", dir=artifacts)).resolve()  # Allocate a unique cluster directory.
    if not cluster.is_relative_to(artifacts):  # Verify the cleanup boundary before any recursive removal.
        raise RuntimeError("Temporary cluster escaped the artifact directory.")  # Refuse an unsafe target.
    initdb: str | None = shutil.which("initdb")  # Prefer an already configured native tool.
    pg_ctl: str | None = shutil.which("pg_ctl")  # Reuse the same PostgreSQL installation.
    if initdb is None or pg_ctl is None:  # Require the documented local test dependency.
        raise RuntimeError("Put PostgreSQL initdb and pg_ctl on PATH before running database checks.")  # Avoid silently using a remote database.
    with socket.socket() as listener:  # Ask the operating system for a free loopback port.
        listener.bind(("127.0.0.1", 0))  # Keep the cluster local to this machine.
        port: int = listener.getsockname()[1]  # Capture the selected port.
    password: str = secrets.token_urlsafe(32)  # Never persist a reusable credential.
    password_file: Path = cluster / "initial-password"  # Pass initdb's password through a temporary file.
    password_file.write_text(password, encoding="utf-8")  # Keep the value out of command lines and logs.
    flags: int = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0  # Hide background helper windows.
    started: bool = False  # Stop only a successfully started cluster.
    try:  # Always remove the password file and cluster afterward.
        result: subprocess.CompletedProcess[str] = subprocess.run([initdb, "-D", str(cluster / "data"), "-U", "test_admin", "--pwfile", str(password_file), "--auth-host=scram-sha-256", "--auth-local=scram-sha-256", "--encoding=UTF8", "--no-locale"], capture_output=True, text=True, creationflags=flags)  # Provision normal password authentication.
        password_file.unlink(missing_ok=True)  # Remove the one-time password immediately after initialization.
        if result.returncode:  # Report setup errors without including credentials.
            print(result.stderr)  # Initdb reports paths and configuration failures only.
            return result.returncode  # Stop before running any application code.
        subprocess.run([pg_ctl, "-D", str(cluster / "data"), "-l", str(cluster / "postgres.log"), "-o", f"-h 127.0.0.1 -p {port}", "-w", "start"], check=True, stdout=subprocess.DEVNULL, creationflags=flags)  # Start the isolated loopback server.
        started = True  # Ensure the cluster is stopped in finally.
        database: str = "project_a_test_" + secrets.token_hex(6)  # Mark the database as disposable.
        conninfo: str = make_conninfo(host="127.0.0.1", port=port, dbname="postgres", user="test_admin", password=password, sslmode="disable")  # Use ephemeral local credentials only.
        with psycopg.connect(conninfo, autocommit=True) as connection:  # Create a fresh database for this run.
            connection.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(database)))  # Quote the generated identifier.
        environment: dict[str, str] = dict(os.environ)  # Preserve executable paths without reading local secret files.
        environment.update({"POSTGRES_HOST": "127.0.0.1", "POSTGRES_PORT": str(port), "POSTGRES_DB": database, "POSTGRES_USER": "test_admin", "POSTGRES_PASSWORD": password, "PGSSLMODE": "disable", "PROJECT_A_DISPOSABLE_DB": database, "APP_JWT_SECRET": secrets.token_urlsafe(48), "PYTHON_DOTENV_DISABLED": "1", "LANGSMITH_TRACING": "false", "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", "DEEPSEEK_API_KEY": "test-placeholder", "OPENAI_API_KEY": "test-placeholder"})  # Isolate every dependency from live settings.
        environment.pop("LANGSMITH_AGENT_ID", None)  # Avoid inherited standalone tracing addresses.
        command: list[str] = [sys.executable, "-m", "pytest", "-c", str(workspace.parent / "src/pyproject.toml"), "-q", *sys.argv[1:]]  # Keep configuration stable for workspace test selections.
        return subprocess.run(command, cwd=workspace.parent / "src", env=environment).returncode  # Run through the same interpreter as the app.
    finally:  # Stop the cluster even when a test fails.
        password_file.unlink(missing_ok=True)  # Never leave temporary credentials behind.
        if started:  # Shut down the temporary server before removing files.
            subprocess.run([pg_ctl, "-D", str(cluster / "data"), "-m", "immediate", "-w", "stop"], stdout=subprocess.DEVNULL, creationflags=flags, check=True)  # Stop only this generated cluster.
        if cluster.is_relative_to(artifacts) and cluster.name.startswith("postgres-"):  # Recheck the absolute cleanup target.
            shutil.rmtree(cluster)  # Remove this run's disposable state only.


if __name__ == "__main__":  # Keep import safe for tooling.
    raise SystemExit(main())  # Preserve the test process exit status.

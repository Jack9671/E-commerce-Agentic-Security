"""Manage only the named disposable Docker stack; never load the application .env."""  # Keep development data separate from Supabase.

import argparse  # Expose explicit local operations.
import json  # Save non-secret demonstration identifiers.
import os  # Supply local settings to child processes.
from pathlib import Path  # Anchor all paths to this checkout.
import secrets  # Generate private local credentials.
import subprocess  # Run Docker and the selected server environment.
import sys  # Reuse the interpreter selected by the developer.
import psycopg  # Initialize the disposable databases.
from psycopg import sql  # Quote database and role identifiers.
from psycopg.conninfo import make_conninfo  # Keep passwords out of connection error output.
from synthetic_logins import prepare_synthetic_logins  # Prepare all canonical seed logins with real Argon2 hashes.

BACKEND: Path = Path(__file__).resolve().parents[2]  # Locate backend without relying on the shell directory.
ROOT: Path = BACKEND.parent  # Locate canonical SQL scripts.
SOURCE: Path = BACKEND  # Locate shared startup and local configuration.
ENV: Path = SOURCE / ".env.local"  # Never overwrite the existing .env.
MANIFEST: Path = BACKEND / "agent_workspace/artifacts/local-demo.json"  # Save only synthetic account identifiers.
sys.path.insert(0, str(SOURCE))  # Import the startup validator without importing any provider clients.
from serve import LOCAL_BUSINESS, LOCAL_CONVERSATIONS, local_environment  # Share the fail-closed local target check.


def configure() -> None:  # Generate local configuration exactly once.
    if ENV.exists():  # Keep container and database credentials stable across restarts.
        local_environment(ENV)  # Refuse to reuse a remote or malformed profile.
        print("Existing validated .env.local retained.")  # Never print secrets.
        return  # Configuration is repeatable without password rotation.
    password: str = secrets.token_hex(24)  # Keep generated URI credentials URL-safe.
    values: dict[str, str] = {"POSTGRES_HOST": "127.0.0.1", "POSTGRES_PORT": "15432", "POSTGRES_DB": LOCAL_BUSINESS, "AGENT_DATA_DB": LOCAL_BUSINESS, "PROJECT_A_DISPOSABLE_DB": LOCAL_BUSINESS, "POSTGRES_USER": "local_admin", "POSTGRES_PASSWORD": password, "PGSSLMODE": "disable", "POSTGRES_CUSTOMER_READER_USER": "agent_customer_reader", "POSTGRES_CUSTOMER_READER_PASSWORD": secrets.token_hex(24), "POSTGRES_SELLER_READER_USER": "agent_seller_reader", "POSTGRES_SELLER_READER_PASSWORD": secrets.token_hex(24), "APP_RLS_SIGNING_KEY": secrets.token_hex(32), "APP_JWT_SECRET": secrets.token_hex(32), "APP_ACCESS_TOKEN_MINUTES": "60", "DATABASE_URI": f"postgresql+asyncpg://local_admin:{password}@127.0.0.1:15432/{LOCAL_CONVERSATIONS}?sslmode=disable", "REDIS_URI": "redis://127.0.0.1:16379/0", "DEEPSEEK_API_KEY": "replace_with_your_deepseek_key", "OPENAI_API_KEY": "replace_with_your_openai_key", "LANGSMITH_TRACING": "false", "PG_POOL_SIZE": "5", "PG_MAX_OVERFLOW": "0", "N_JOBS_PER_WORKER": "1"}  # Every database setting is local.
    with ENV.open("x", encoding="utf-8") as output:  # Refuse to replace an existing file.
        output.write("# Generated local configuration; never copy database settings from .env.\n")  # Explain the isolation boundary.
        output.writelines(f"{key}={value}\n" for key, value in values.items())  # Keep credentials in the ignored local file only.
    print("Created ignored .env.local; add provider keys there for live chat.")  # Do not copy provider secrets automatically.


def compose(*arguments: str) -> None:  # Use only this stack and its explicit local settings.
    local_environment(ENV)  # Validate before starting or deleting local resources.
    environment: dict[str, str] = dict(os.environ)  # Keep Docker Desktop's executable and context settings.
    environment.update(local_environment(ENV))  # Override inherited production credentials before interpolation.
    subprocess.run(["docker", "compose", "--project-name", "project-a-langhost-local", "--env-file", str(ENV), "-f", str(BACKEND / "compose.local.yaml"), *arguments], check=True, env=environment)  # Never invoke the upstream example stack.


def seed() -> None:  # Initialize only an empty, marked loopback business database.
    values: dict[str, str] = local_environment(ENV)  # Validate before connecting.
    options: dict[str, str | int] = {"host": values["POSTGRES_HOST"], "port": int(values["POSTGRES_PORT"]), "user": values["POSTGRES_USER"], "password": values["POSTGRES_PASSWORD"], "sslmode": "disable", "connect_timeout": 10}  # Use generated local credentials only.
    with psycopg.connect(make_conninfo(dbname="postgres", **options), autocommit=True) as admin:  # Connect to this container's maintenance database.
        for name in (LOCAL_BUSINESS, LOCAL_CONVERSATIONS):  # Create separate databases for conflicting store names.
            if not admin.execute("SELECT 1 FROM pg_database WHERE datname=%s", (name,)).fetchone():  # Preserve databases on ordinary startup.
                admin.execute(sql.SQL("CREATE DATABASE {} ").format(sql.Identifier(name)))  # Never infer database names from remote settings.
    with psycopg.connect(make_conninfo(dbname=LOCAL_BUSINESS, **options), autocommit=True) as connection:  # Canonical seed includes explicit transaction boundaries.
        if connection.execute("SELECT to_regclass('public.local_setup_marker')").fetchone()[0]:  # Keep mutated demonstration data across restarts.
            current_schema: bool = connection.execute("SELECT to_regclass('public.customer_address') IS NOT NULL AND (SELECT count(*) = 3 FROM information_schema.columns WHERE table_schema='public' AND table_name='order' AND column_name IN ('receiver_name', 'receiver_phone', 'delivered_at'))").fetchone()[0]  # Detect a retained database from the older public schema.
            if not current_schema:  # Preserve existing data rather than silently claiming an upgrade.
                raise RuntimeError("Local database uses the older public schema; stop the backend and explicitly reset/reseed the disposable stack to use the updated SQL.")  # Never reset data automatically.
            print("Local databases already initialized; reset explicitly for a fresh demonstration.")  # Avoid duplicate seed rows.
            if MANIFEST.exists():  # Re-display only synthetic identifiers.
                print(MANIFEST.read_text(encoding="utf-8"))  # Never include database credentials.
            return  # Do not modify an initialized database.
        if connection.execute("SELECT to_regclass('public.account')").fetchone()[0]:  # Refuse a partially initialized or unrelated database.
            raise RuntimeError("Business tables already exist without the local marker; use the explicit local reset.")  # Do not overwrite data.
        base: Path = ROOT / "script/postgresql_initialization"  # Reuse canonical SQL rather than copying schemas.
        scripts: list[Path] = [base / "create_schema_and_data/create_public_schema/create_tables.sql", base / "create_schema_and_data/create_public_schema/insert_synthetic_data.sql", *sorted((base / "enforce_security").glob("00[1-4]_*.sql")), base / "create_schema_and_data/create_agent_data_schema/create_agent_data_schema.sql", base / "create_schema_and_data/create_agent_data_schema/create_agent_action_budget_tables.sql"]  # Respect role and schema dependencies.
        for path in scripts:  # Stop on any incomplete initialization.
            connection.execute(path.read_text(encoding="utf-8"))  # Apply only to the disposable database.
        connection.execute("COMMIT")  # Finish any explicit transaction left by the canonical seed.
        with connection.transaction():  # Finish credential setup and the success marker atomically.
            for role, key in (("agent_customer_reader", "POSTGRES_CUSTOMER_READER_PASSWORD"), ("agent_seller_reader", "POSTGRES_SELLER_READER_PASSWORD")):
                connection.execute(sql.SQL("ALTER ROLE {} PASSWORD {}").format(sql.Identifier(role), sql.Literal(values[key])))  # Replace local seed passwords with generated values.
            connection.execute("UPDATE app_private.identity_secret SET secret=%s WHERE id=1", (values["APP_RLS_SIGNING_KEY"],))  # Match the backend's generated signing key.
            connection.execute("CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA extensions")  # Prepare the application's memory/document store.
            order = connection.execute("SELECT o.order_id, o.customer_id, s.seller_id, o.store_id FROM public.\"order\" o JOIN public.seller s USING(store_id) WHERE o.status='delivered' AND NOT EXISTS (SELECT 1 FROM public.complaint c WHERE c.order_id=o.order_id AND c.type='refund' AND c.status IN ('pending','approved')) ORDER BY o.order_id LIMIT 1").fetchone()  # Choose one actual eligible seeded order.
            if order is None:  # Require a real shared demonstration instead of guessed identifiers.
                raise RuntimeError("The canonical synthetic seed has no eligible demonstration order.")  # Leave the stack marked incomplete.
            prepared: dict[str, int] = prepare_synthetic_logins(connection, apply=True)  # Keep canonical emails and prepare every seed account.
            if prepared["unrecognized"]:  # Refuse to mark an incomplete fresh credential setup as successful.
                raise RuntimeError("The canonical seed contains an unrecognized credential format.")  # Roll back setup without guessing passwords.
            connection.execute("CREATE TABLE public.local_setup_marker (version integer NOT NULL)")  # Mark only fully initialized local data.
            connection.execute("INSERT INTO public.local_setup_marker VALUES (1)")  # Make repeat setup non-destructive.
    manifest: dict[str, int | str] = dict(zip(("order_id", "customer_id", "seller_id", "store_id"), order))  # Record actual seed identities.
    manifest.update(customer_email=f"customer{order[1]}@market-demo.local", seller_email=f"seller{order[2]}@market-demo.local")  # Preserve canonical seed identities in the guide.
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)  # Keep outputs in the ignored workspace artifacts.
    MANIFEST.write_text(json.dumps(manifest, indent=2), encoding="utf-8")  # Exclude passwords and tokens.
    print(json.dumps(manifest, indent=2))  # Show which customer and seller own the demonstration order.


def main() -> None:  # Expose a small repeatable local workflow.
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)  # Explain the local boundary.
    parser.add_argument("action", choices=["configure", "up", "seed", "stop", "reset", "image", "container"])  # Require an explicit operation.
    args: argparse.Namespace = parser.parse_args()  # Read the requested operation.
    if args.action == "configure":  # Generate local credentials without touching Docker.
        configure()  # Preserve the existing production .env.
    elif args.action == "up":  # Start only PostgreSQL and Redis.
        compose("up", "-d", "--wait", "postgres", "redis")  # Wait for health before seeding.
        seed()  # Initialize once after dependencies are available.
    elif args.action == "seed":  # Support explicit initialization after manual container startup.
        seed()  # Apply the same local-only checks.
    elif args.action == "stop":  # Preserve named volumes.
        compose("--profile", "app", "down")  # Include the optional app container when stopping this project.
    elif args.action == "reset":  # This action deliberately discards disposable data only.
        compose("--profile", "app", "down", "--volumes")  # Stop the optional app before removing this named project's volumes.
        MANIFEST.unlink(missing_ok=True)  # Remove obsolete synthetic identifiers.
    elif args.action == "image":  # Build the exact image used by the Compose app profile.
        compose("--profile", "app", "build", "app")  # Use backend as the isolated build context.
    else:  # Verify the deployment image against the already seeded databases.
        compose("--profile", "app", "up", "-d", "app")  # Serve the container on loopback port 2025.


if __name__ == "__main__":  # Keep helpers safe to import in unit tests.
    try:  # Sanitize dependency failures before returning to a novice shell user.
        main()  # Perform the explicit local operation.
    except psycopg.Error as error:  # Database exceptions can contain credentials or SQL.
        print(f"Local database setup failed ({type(error).__name__}); verify Docker health or reset the disposable stack.", file=sys.stderr)  # Expose a safe category only.
        raise SystemExit(1) from None  # Preserve a failing command status.

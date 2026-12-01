"""Inspect deployment prerequisites without changing Supabase; prepare ignored Render settings."""  # Never initialize or seed remote databases.

import argparse  # Select explicit private input files.
import hashlib  # Verify signed reader identities.
import hmac  # Match the application's database identity contract.
import json  # Write a sanitized readiness report.
from pathlib import Path  # Keep private outputs inside the ignored backend configuration area.
import secrets  # Generate a separate deployment signing key.
import time  # Bound identity claims used by read-only probes.
from typing import Any  # Type database and provider responses.
from urllib.parse import unquote, urlsplit  # Distinguish the two Supabase projects without logging credentials.
from dotenv import dotenv_values, set_key  # Preserve literal credential values in private files.
import psycopg  # Inspect the actual session-pooler connection.
from psycopg.conninfo import make_conninfo  # Avoid putting passwords in command arguments.

ROOT: Path = Path(__file__).resolve().parents[3]  # Anchor paths to this checkout.
SOURCE: Path = ROOT / "backend"  # Locate private operator files.
REPORT: Path = ROOT / "backend/agent_workspace/artifacts/render-readiness.json"  # Exclude readiness artifacts from Git.
BUSINESS_KEYS: tuple[str, ...] = ("POSTGRES_HOST", "POSTGRES_PORT", "POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_CUSTOMER_READER_USER", "POSTGRES_CUSTOMER_READER_PASSWORD", "POSTGRES_SELLER_READER_USER", "POSTGRES_SELLER_READER_PASSWORD", "APP_RLS_SIGNING_KEY", "DEEPSEEK_API_KEY", "OPENAI_API_KEY")  # Include only settings requested by the Blueprint.
TABLE_COLUMNS: dict[str, set[str]] = {  # Check the application-facing shape without reading business records.
    "account": {"account_id", "name", "role", "email", "password_hash"},  # Support authentication.
    "store": {"store_id", "name", "address", "seller_notes"},  # Support seller stores.
    "customer": {"customer_id", "wallet_balance_vnd"},  # Support wallet credit.
    "seller": {"seller_id", "store_id"},  # Resolve ownership through stores.
    "customer_address": {"address_id", "customer_id", "label", "is_default", "receiver_name", "phone", "province_name", "district_name", "ward_name", "street", "updated_at"},  # Include the newest saved-address schema.
    "order": {"order_id", "customer_id", "store_id", "receiver_name", "receiver_phone", "delivery_address", "status", "total_amount_vnd", "created_at", "delivered_at"},  # Include required receiver fields.
    "item": {"item_id", "store_id", "name", "current_price_vnd", "stock_quantity", "image_url"},  # Include image metadata.
    "order_item_pair": {"order_id", "item_id", "quantity", "snapshot_price_vnd"},  # Preserve order totals.
    "complaint": {"complaint_id", "customer_id", "order_id", "description", "type", "status", "created_at"},  # Support refund status checks.
    "complaint_refund": {"complaint_refund_id", "amount_vnd"},  # Support full-order refunds.
    "complaint_delivery": {"complaint_delivery_id", "new_delivery_address"},  # Preserve delivery subtype inspection.
    "complaint_others": {"complaint_others_id", "complaint_id"},  # Preserve other complaint inspection.
    "refund_transaction": {"refund_transaction_id", "complaint_refund_id", "order_id", "amount_vnd"},  # Preserve transaction inspection.
}  # Finish the current public-schema requirements.


def private_values(path: Path) -> dict[str, str]:  # Read one explicit file without ambient environment fallback.
    if not path.is_file():  # Make missing prerequisites visible.
        return {}  # Let the report list missing setting names.
    return {key: value for key, value in dotenv_values(path, interpolate=False).items() if value is not None}  # Never expand dollar signs inside credentials.


def inspect_business(values: dict[str, str]) -> list[str]:  # Perform read-only checks with all three existing database logins.
    issues: list[str] = []  # Collect only safe setting/schema names.
    options: dict[str, Any] = {"host": values["POSTGRES_HOST"], "port": values["POSTGRES_PORT"], "dbname": values["POSTGRES_DB"], "sslmode": "require", "connect_timeout": 10, "options": "-c default_transaction_read_only=on -c statement_timeout=10000"}  # Make every remote transaction read-only from connection startup.
    with psycopg.connect(make_conninfo(**options, user=values["POSTGRES_USER"], password=values["POSTGRES_PASSWORD"])) as connection:  # Do not construct application pools or clients.
        rows: list[Any] = connection.execute("SELECT table_name, column_name FROM information_schema.columns WHERE table_schema='public'").fetchall()  # Read metadata only.
        for table, expected in TABLE_COLUMNS.items():  # Detect missing schema before deployment.
            actual: set[str] = {column for name, column in rows if name == table}  # Group existing columns.
            issues.extend(f"Missing column: public.{table}.{column}" for column in sorted(expected - actual))  # Avoid recording row contents.
        for name in ("agent_data.agent_token_windows", "agent_data.agent_run_leases", "app_private.identity_secret", "app_auth.current_account_id()"):  # Check budgets and signed identity infrastructure.
            lookup: str = "SELECT to_regprocedure(%s)" if name.endswith("()") else "SELECT to_regclass(%s)"  # Distinguish functions from relations.
            if connection.execute(lookup, (name,)).fetchone()[0] is None:  # Report absent prerequisites without creating them.
                issues.append("Missing database object: " + name)  # Keep report content safe.
        extensions: set[str] = {row[0] for row in connection.execute("SELECT extname FROM pg_extension").fetchall()}  # Confirm vector and HMAC support.
        issues.extend("Missing extension: " + name for name in ("vector", "pgcrypto") if name not in extensions)  # Require the deployed store prerequisites.
        policies: set[str] = {row[0] for row in connection.execute("SELECT policyname FROM pg_policies WHERE schemaname='public'").fetchall()}  # Confirm the new saved-address policy exists.
        if "customer_read_addresses" not in policies:  # The current initialization scripts protect saved addresses.
            issues.append("Missing policy: customer_read_addresses")  # Require deliberate security preparation.
        unsafe: list[Any] = connection.execute("SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND c.relname = ANY(%s) AND NOT c.relrowsecurity", (list(TABLE_COLUMNS),)).fetchall()  # Check row security on all current business tables.
        issues.extend("Row security disabled: public." + row[0] for row in unsafe)  # Do not silently deploy with incomplete reader policies.
        for number in (1, 2):  # Exercise server-side prepared execution over the actual session pooler.
            assert connection.execute("SELECT %s::integer", (number,), prepare=True).fetchone()[0] == number  # Prove the query can be reused.
        account_ids: dict[str, int] = dict(connection.execute("SELECT role::text, min(account_id) FROM public.account WHERE role IN ('customer','seller') GROUP BY role").fetchall())  # Select only an internal identifier per role.
    for role in ("customer", "seller"):  # Verify the existing reader passwords and signed identity function.
        user: str = values[f"POSTGRES_{role.upper()}_READER_USER"]  # Use the project-qualified session-pooler login.
        with psycopg.connect(make_conninfo(**options, user=user, password=values[f"POSTGRES_{role.upper()}_READER_PASSWORD"])) as connection:  # All reader probes remain read-only.
            if role not in account_ids:  # Avoid inventing remote demonstration accounts.
                issues.append("No existing " + role + " account is available for a signed reader probe.")  # Do not register accounts during inspection.
                continue  # Report this prerequisite for the operator.
            identity: int = account_ids[role]  # Keep identifiers in memory only.
            expiry: int = int(time.time()) + 60  # Bound the trusted claim.
            signature: str = hmac.new(values["APP_RLS_SIGNING_KEY"].encode(), f"{identity}:{expiry}:{user.partition('.')[0]}".encode(), hashlib.sha256).hexdigest()  # Match the production session-user contract.
            connection.execute("SELECT set_config('app.account_id', %s, true), set_config('app.expires_at', %s, true), set_config('app.signature', %s, true)", (str(identity), str(expiry), signature))  # Set transaction-local claim values without modifying tables.
            if connection.execute("SELECT app_auth.current_account_id()").fetchone()[0] != identity:  # Validate signing and session-user resolution together.
                issues.append("Signed reader identity failed for " + role)  # Keep account identifiers private.
            connection.execute('SELECT receiver_name, receiver_phone, delivered_at FROM public."order" LIMIT 0')  # Check the new order column grants.
            connection.execute("SELECT image_url FROM public.item LIMIT 0")  # Check image metadata grants.
            if role == "customer":  # Only customers should read their saved addresses.
                connection.execute("SELECT street FROM public.customer_address LIMIT 0")  # Check the new address grant.
    return issues  # Never return credentials or business rows.


def inspect_conversation(uri: str, business: dict[str, str]) -> list[str]:  # Inspect the separate target without migrations.
    target = urlsplit(uri)  # Parse the URI privately.
    if target.hostname == business["POSTGRES_HOST"] and unquote(target.username or "") == business["POSTGRES_USER"] and target.path.lstrip("/") == business["POSTGRES_DB"]:  # Reject the known public.store collision.
        return ["DATABASE_URI points to the business database; a separate conversation database is required."]  # Do not connect to an ambiguous target.
    if target.port != 5432 or "sslmode=require" not in target.query or not (target.hostname or "").endswith(".pooler.supabase.com"):  # Keep the documented first deployment path explicit.
        return ["DATABASE_URI must use the separate Supabase session pooler on port 5432 with sslmode=require."]  # Do not print its value.
    with psycopg.connect(make_conninfo(host=target.hostname, port=target.port, dbname=unquote(target.path.lstrip("/")), user=unquote(target.username or ""), password=unquote(target.password or ""), sslmode="require", connect_timeout=10, options="-c default_transaction_read_only=on")) as connection:  # Read only conversation metadata.
        if connection.execute("SELECT to_regclass('public.account')").fetchone()[0]:  # An ordinary conversation project should not contain the business account table.
            return ["Conversation target contains business tables; inspect the project choice."]  # Prevent migration into the wrong project.
        if connection.execute("SELECT to_regclass('public.alembic_version')").fetchone()[0] is None:  # Migrations remain an explicit operator step.
            return ["Conversation migrations have not been applied."]  # Never run migrations during preflight.
    return []  # Successful connection is separate from actual LangHost runtime startup.


def prepare_settings(business: dict[str, str], uri: str, destination: Path) -> None:  # Write a private dashboard-import file only after successful checks.
    if destination.resolve() != (SOURCE / ".env").resolve():  # Keep cloud settings in the single ignored configuration file.
        raise ValueError("Render settings must use backend/.env.")  # Refuse arbitrary public output paths.
    previous: dict[str, str] = private_values(destination)  # Preserve an existing deployment signing key.
    jwt_secret: str = previous.get("APP_JWT_SECRET") or secrets.token_hex(32)  # Generate a distinct strong key once.
    if jwt_secret == business["APP_RLS_SIGNING_KEY"] or len(jwt_secret.encode()) < 32:  # Keep the two signing responsibilities separate.
        raise ValueError("The deployment signing secret must be distinct and at least 32 bytes.")  # Omit secret values.
    settings: dict[str, str] = {key: business[key] for key in BUSINESS_KEYS}  # Include only remote application settings.
    settings.update(DATABASE_URI=uri, PGSSLMODE="require", APP_JWT_SECRET=jwt_secret, APP_ACCESS_TOKEN_MINUTES="60", LANGSMITH_TRACING="false", LG_RUNTIME_PG_AUTO_MIGRATE="false", PG_POOL_SIZE="5", PG_MAX_OVERFLOW="0", N_JOBS_PER_WORKER="1")  # Let the Blueprint supply REDIS_URI separately.
    destination.touch(exist_ok=True)  # Preserve file identity while updating selected settings.
    for key, value in settings.items():  # Quote values using the same parser used for verification.
        set_key(str(destination), key, value, quote_mode="always")  # Never print the private dashboard-import file.


def main() -> int:  # Produce a safe checklist before entering Render.
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)  # Describe the read-only boundary.
    parser.add_argument("--business-env", type=Path, default=SOURCE / ".env")  # Select the existing business credentials explicitly.
    parser.add_argument("--conversation-env", type=Path, help="Optional override; defaults to --business-env.")  # Read both cloud connections from one file by default.
    parser.add_argument("--prepare", action="store_true")  # Require explicit creation of a private settings file.
    args: argparse.Namespace = parser.parse_args()  # Read operator choices.
    values: dict[str, str] = private_values(args.business_env)  # Do not import local database settings.
    missing: list[str] = [key for key in BUSINESS_KEYS if not values.get(key) or values[key].startswith(("replace_", "<"))]  # Report names only.
    report: dict[str, Any] = {"business": [], "conversations": [], "settings_prepared": False}  # Never include secrets or row contents.
    if missing:  # Avoid partial connections with inherited credentials.
        report["business"] = ["Missing private setting: " + key for key in missing]  # Keep diagnostics actionable.
    elif values["POSTGRES_PORT"] != "5432" or not values["POSTGRES_HOST"].endswith(".pooler.supabase.com"):  # Select the documented encrypted session-pooler path.
        report["business"] = ["Business connection must use the Supabase session pooler on port 5432."]  # Leave credentials untouched.
    else:  # Inspect existing remote prerequisites without writes.
        try:  # Sanitize errors that might contain database connection details.
            report["business"] = inspect_business(values)  # Check schema and reader execution.
        except psycopg.Error as error:  # Keep credentials out of tracebacks.
            report["business"].append("Business inspection failed: " + type(error).__name__)  # Record only a safe failure category.
    uri: str = private_values(args.conversation_env or args.business_env).get("DATABASE_URI", "")  # Keep distinct database settings in the same cloud file.
    if not uri:  # Keep the missing second project visible.
        report["conversations"] = ["Missing DATABASE_URI in the selected conversation environment file."]  # Require user-supplied second-project credentials.
    elif not missing:  # A distinct target can be checked independently of other business schema gaps.
        try:  # Sanitize connection errors.
            report["conversations"] = inspect_conversation(uri, values)  # No migrations or application startup occur here.
        except (psycopg.Error, ValueError) as error:  # URI parsing and connection failures can contain sensitive text.
            report["conversations"] = ["Conversation inspection failed: " + type(error).__name__]  # Report the safe category only.
    if args.prepare and not report["business"] and not report["conversations"]:  # Never label incomplete settings ready.
        prepare_settings(values, uri, SOURCE / ".env")  # Keep prepared cloud settings in the existing ignored file.
        report["settings_prepared"] = True  # Confirm creation without printing its content.
    REPORT.parent.mkdir(parents=True, exist_ok=True)  # Keep transient reports under artifacts.
    REPORT.write_text(json.dumps(report, indent=2), encoding="utf-8")  # Store safe readiness findings only.
    print(json.dumps(report, indent=2))  # Make blockers visible without revealing credentials.
    return int(bool(report["business"] or report["conversations"]))  # Fail when cloud prerequisites remain incomplete.


if __name__ == "__main__":  # Support explicit operator invocation.
    raise SystemExit(main())  # Return the readiness result to PowerShell.

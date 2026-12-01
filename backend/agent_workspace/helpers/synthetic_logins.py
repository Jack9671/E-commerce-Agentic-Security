"""Explicitly prepare canonical synthetic credentials without changing business records."""  # Never run automatically during login.

import argparse  # Require an explicit configuration file and write action.
import json  # Report counts without passwords, hashes, or tokens.
from pathlib import Path  # Resolve the selected environment file.
from typing import Any  # Support tuple and dictionary connection row factories.
from dotenv import dotenv_values  # Never fall back to another environment profile.
import psycopg  # Keep each credential preparation transactional.
from psycopg.rows import dict_row  # Read account identifiers consistently.
from pwdlib import PasswordHash  # Use the application's Argon2 configuration.


def prepare_synthetic_logins(connection: psycopg.Connection[Any], *, apply: bool = False) -> dict[str, int]:  # Prepare only exact canonical seed placeholders.
    with connection.cursor(row_factory=dict_row) as cursor:  # Avoid depending on the caller's row format.
        cursor.execute("SELECT account_id, password_hash FROM public.account WHERE role IN ('customer', 'seller') AND lower(email) = role::text || account_id::text || '@market-demo.local' ORDER BY account_id")  # Exclude real registrations and unrelated identifiers.
        accounts: list[dict[str, Any]] = cursor.fetchall()  # Keep stored hashes in process memory only.
    report: dict[str, int] = {"matched": len(accounts), "placeholders": 0, "already_hashed": 0, "unrecognized": 0, "upgraded": 0}  # Expose safe counts only.
    replacements: list[tuple[str, int, str]] = []  # Prepare hashes before acquiring update locks.
    hasher: PasswordHash = PasswordHash.recommended()  # Match production authentication.
    for account in accounts:  # Preserve every existing valid hash or custom credential.
        identity: int = account["account_id"]  # Derive the documented synthetic password from the seed identifier.
        stored: str = account["password_hash"]  # Never print the stored credential.
        expected: str = f"default_{identity}"  # Match the canonical SQL placeholder convention.
        if stored == expected:  # Upgrade only a known unprepared synthetic credential.
            report["placeholders"] += 1  # Count eligible rows even in inspection mode.
            if apply:  # Hash only when an explicit preparation is requested.
                replacements.append((hasher.hash(expected), identity, stored))  # Use a distinct Argon2 salt for every account.
        elif stored.startswith("$argon2"):  # Preserve prepared accounts and their current passwords.
            report["already_hashed"] += 1  # A rerun does not rotate their credentials.
        else:  # Refuse to guess an unrelated credential's password.
            report["unrecognized"] += 1  # Report the remaining preparation gap without exposing values.
    if replacements:  # Leave inspection mode entirely read-only.
        with connection.transaction():  # Roll back all this batch's updates if any account changed unexpectedly.
            with connection.cursor() as cursor:  # Parameterize credentials instead of composing SQL text.
                for replacement, identity, previous in replacements:  # Keep row-lock order deterministic.
                    cursor.execute("UPDATE public.account SET password_hash = %s WHERE account_id = %s AND password_hash = %s AND role IN ('customer', 'seller') AND lower(email) = role::text || account_id::text || '@market-demo.local'", (replacement, identity, previous))  # Change only the credential column on the exact seed account.
                    if cursor.rowcount != 1:  # Protect a concurrent password change.
                        raise RuntimeError("A synthetic credential changed during preparation; the batch was rolled back.")  # Preserve the other account's update.
                    report["upgraded"] += 1  # Return counts only after the transaction succeeds.
    return report  # Never return credentials or private business data.


def main() -> None:  # Provide an explicit operator action for existing synthetic databases.
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)  # Explain the scope before any connection.
    parser.add_argument("--env-file", type=Path, required=True)  # Require the operator to select the business configuration.
    parser.add_argument("--apply", action="store_true", help="Replace exact synthetic plaintext placeholders with Argon2 hashes.")  # Default to inspection without writes.
    args: argparse.Namespace = parser.parse_args()  # Read the requested operation.
    if not args.env_file.is_file():  # A missing selected profile cannot fall back to Supabase.
        raise SystemExit("The selected environment file does not exist.")  # Stop before opening a connection.
    values: dict[str, str | None] = dict(dotenv_values(args.env_file, interpolate=False))  # Preserve literal credential characters.
    host: str = values.get("POSTGRES_HOST") or ""  # Validate the explicit target.
    database: str = values.get("POSTGRES_DB") or ""  # Never infer another business database.
    local: bool = host == "127.0.0.1" and (database == "project_a_local" or database.startswith("project_a_test_"))  # Permit only named disposable local databases.
    cloud: bool = host.endswith((".supabase.com", ".supabase.co")) and database == "postgres"  # Permit the explicitly selected Supabase business project.
    if not (local or cloud):  # Refuse arbitrary remote hosts or unrecognized local names.
        raise SystemExit("Expected a named local business database or an explicit Supabase business profile.")  # Never print connection settings.
    try:  # Keep database error details out of operator output.
        with psycopg.connect(host=host, port=values.get("POSTGRES_PORT") or "5432", dbname=database, user=values.get("POSTGRES_USER"), password=values.get("POSTGRES_PASSWORD"), sslmode="require" if cloud else "disable", connect_timeout=12, autocommit=True, prepare_threshold=None) as connection:  # Do not initialize schemas or load seed SQL.
            report: dict[str, int] = prepare_synthetic_logins(connection, apply=args.apply)  # Write only when --apply was selected.
        print(json.dumps({"applied": args.apply, **report}))  # Omit passwords, hashes, connection strings, and tokens.
    except (psycopg.Error, RuntimeError) as error:  # Sanitize both database and concurrent-update failures.
        raise SystemExit(f"Synthetic credential preparation failed ({type(error).__name__}).") from None  # Preserve a failing exit status without credential disclosure.


if __name__ == "__main__":  # Keep imports safe for local setup and regression tests.
    main()  # Require explicit operator arguments for live preparation.

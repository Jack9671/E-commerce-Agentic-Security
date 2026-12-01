"""Run one bounded live-provider smoke check against throwaway local storage."""  # No cloud database settings are imported.

import json  # Write a credential-free server configuration and result summary.
import os  # Supply a private child-process environment.
from pathlib import Path  # Keep temporary artifacts in the backend agent workspace.
import secrets  # Generate isolated database names and synthetic credentials.
import socket  # Allocate a free loopback port.
import subprocess  # Own the bounded live server process.
import sys  # Reuse the installed LangHost Python environment.
import tempfile  # Isolate logs and counters under ignored artifacts.
import time  # Bound readiness and live work to three minutes.
from threading import Timer  # Stop a blocked provider request at the shared hard deadline.
from typing import Any  # Type native HTTP responses.
from dotenv import dotenv_values  # Read only the two explicitly selected provider credentials.
import httpx  # Exercise real native streaming and management endpoints.
import psycopg  # Manage only uniquely named disposable databases.
from psycopg import sql  # Quote local database identifiers safely.
from psycopg.conninfo import make_conninfo  # Keep connection passwords out of process arguments.
from local_deployment import ROOT, BACKEND, ENV, local_environment  # Reuse the fail-closed local profile guard.


def main() -> int:  # Run only when explicitly invoked after deterministic checks pass.
    values: dict[str, str] = local_environment(ENV)  # Prove every database and Redis target is loopback.
    source: dict[str, Any] = dotenv_values(BACKEND / ".env", interpolate=False)  # Read the user's already authorized local credential file.
    providers: dict[str, str] = {key: str(source[key]) for key in ("DEEPSEEK_API_KEY", "OPENAI_API_KEY") if source.get(key)}  # Import no remote database or signing settings.
    if len(providers) != 2:  # Do not substitute fake success when live keys are absent.
        print("Live check incomplete: both provider credentials are required in the private source environment file.")  # Never print credential values.
        return 2  # Report the verification boundary.
    suffix: str = secrets.token_hex(6)  # Keep these records separate from ordinary local data.
    business: str = "project_a_test_live_" + suffix  # Satisfy the disposable-name boundary.
    conversation: str = "project_a_test_live_conversations_" + suffix  # Avoid the business store-table collision.
    workspace: Path = BACKEND / "agent_workspace"  # Keep all helper output in its designated workspace.
    folder: Path = Path(tempfile.mkdtemp(prefix="live-optimaval-", dir=workspace / "artifacts"))  # Save no original upload or credentials.
    counts: Path = folder / "counts.json"  # Retain only the number of model invocations.
    profile: dict[str, str] = {**values, **providers, "POSTGRES_DB": business, "AGENT_DATA_DB": business, "PROJECT_A_DISPOSABLE_DB": business, "DATABASE_URI": f"postgresql+asyncpg://{values['POSTGRES_USER']}:{values['POSTGRES_PASSWORD']}@127.0.0.1:{values['POSTGRES_PORT']}/{conversation}?sslmode=disable", "REDIS_URI": "redis://127.0.0.1:16379/15", "PYTHON_DOTENV_DISABLED": "1", "LANGSMITH_TRACING": "false", "LANGSMITH_ENDPOINT": "http://127.0.0.1:9", "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", "PROJECT_A_LIVE_COUNTS": str(counts)}  # Keep all persistent data on Docker loopback.
    environment: dict[str, str] = dict(os.environ)  # Preserve executable and Docker paths.
    for key in list(environment):  # Remove inherited database alternatives before installing the guarded profile.
        if key.startswith(("POSTGRES_", "APP_", "PG")) or key in {"DATABASE_URI", "REDIS_URI", "AGENT_DATA_DB", "PROJECT_A_ENV_FILE", "LANGSMITH_API_KEY", "LANGCHAIN_API_KEY"}:
            environment.pop(key)  # Prevent accidental cloud database or tracing selection.
    environment.update(profile)  # Supply provider keys to the child privately.
    environment["PYTHONPATH"] = os.pathsep.join([str(workspace / "helpers"), str(BACKEND)])  # Load workspace-only bounds before real graph factories.
    config: Path = folder / "langgraph.json"  # Use the same production auth and custom app.
    config.write_text(json.dumps({"python_version": "3.11", "dependencies": ["../../../agent", "../../../fastapi", "../../helpers"], "graphs": {"agent_with_security_control": "../../helpers/live_provider_fixture.py:secure_agent"}, "auth": {"path": "../../../auth.py:auth", "disable_studio_auth": True}, "http": {"app": "../../../app.py:app", "enable_custom_route_auth": False}}), encoding="utf-8")  # Store no environment values in the configuration.
    with socket.socket() as listener:  # Keep the test separate from daily port 2024.
        listener.bind(("127.0.0.1", 0))  # Select an unused loopback address.
        port: int = listener.getsockname()[1]  # Pass only the port on the command line.
    maintenance: str = make_conninfo(host="127.0.0.1", port=values["POSTGRES_PORT"], dbname="postgres", user=values["POSTGRES_USER"], password=values["POSTGRES_PASSWORD"], sslmode="disable")  # Manage only the guarded local cluster.
    process: subprocess.Popen[Any] | None = None  # Reap only the server started here.
    watchdog: Timer | None = None  # Keep the hard deadline independent of blocking HTTP reads.
    summary: dict[str, Any] = {"complete": False, "chat_conversations": 0, "document_search": False, "memory_updated": False}  # Distinguish partial evidence from complete success.
    with psycopg.connect(maintenance, autocommit=True) as admin:  # Keep cleanup available after any failure.
        try:  # Remove only this run's generated databases afterward.
            for name in (business, conversation):  # Isolate application and native conversation storage.
                admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))  # Create empty local databases.
            with psycopg.connect(make_conninfo(maintenance, dbname=business)) as connection:  # Prepare canonical business and quota tables only.
                base: Path = ROOT / "script/postgresql_initialization/create_schema_and_data"  # Use the checked-in schema as authority.
                for path in (base / "create_public_schema/create_tables.sql", base / "create_agent_data_schema/create_agent_action_budget_tables.sql"):
                    connection.execute(path.read_text(encoding="utf-8"))  # Do not copy or reset ordinary local data.
            deadline: float = time.monotonic() + 180  # Bound startup, upload, both conversations, and delayed reflection together.
            environment["PROJECT_A_LIVE_DEADLINE"] = str(deadline)  # Enforce the same deadline inside provider callbacks.
            with (folder / "server.log").open("w", encoding="utf-8") as output:  # Keep verbose native logs private and ignored.
                process = subprocess.Popen([sys.executable, str(BACKEND / "serve.py"), "--config", str(config), "--port", str(port)], cwd=folder, env=environment, stdout=output, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)  # Run real LangHost and graph factories.
                watchdog = Timer(max(0, deadline - time.monotonic()), lambda: process.kill() if process is not None and process.poll() is None else None)  # Stop only this owned process after three minutes.
                watchdog.daemon = True; watchdog.start()  # Never let a provider timeout expand the approved deadline.
                with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=35, trust_env=False) as client:  # Keep all application HTTP traffic on loopback.
                    ready_deadline: float = min(deadline, time.monotonic() + 45)  # Bound startup separately from provider work.
                    while time.monotonic() < ready_deadline and process.poll() is None:  # Wait only for startup health.
                        try:  # Connection refusal is expected while migrations start.
                            if client.get("/api/health").status_code == 200:
                                break  # Begin bounded operations only after startup succeeds.
                        except httpx.TransportError:
                            pass  # Retry startup reads only.
                        time.sleep(0.2)  # Avoid busy polling.
                    else:
                        raise RuntimeError("Live server startup did not become healthy.")  # Do not expose logs or environment values.
                    credential: str = secrets.token_urlsafe(18)  # Keep demonstration login ephemeral and local.
                    registered: httpx.Response = client.post("/api/auth/seller/register", json={"name": "Live smoke seller", "email": f"live-{suffix}@example.com", "password": credential, "store_name": "Disposable live test store"})  # Create a designated synthetic account.
                    registered.raise_for_status()  # Require real authentication before graph work.
                    headers: dict[str, str] = {"Authorization": "Bearer " + registered.json()["access_token"]}  # Retain tokens in memory only.
                    uploaded: httpx.Response = client.post("/api/optimaval/documents", headers=headers, data={"visibility": "private"}, files={"file": ("saffron-policy.txt", b"The Saffron test shop return window is seventeen days.", "text/plain")})  # Embed exactly one small document.
                    uploaded.raise_for_status()  # Publish no incomplete index.
                    prompts: tuple[str, str] = ("Use search_uploaded_document to find the return window in saffron-policy.txt. State the number of days and cite the filename.", "Please remember that I prefer concise answers. Reply with one short sentence.")  # Keep two conversations short and harmless.
                    for index, _prompt in enumerate(prompts):  # Keep document and memory checks on the one supported graph.
                        mode: str = "secure"  # Retain internal conversation metadata compatibility.
                        graph: str = "agent_with_security_control"  # Never expose the retired graph.
                        if time.monotonic() >= deadline:  # Stop rather than expanding the approved deadline.
                            raise TimeoutError("The bounded live check reached its deadline.")  # Report incomplete verification.
                        thread: dict[str, Any] = client.post("/threads", headers=headers, json={"metadata": {"security_mode": mode, "thinking_mode": "off", "title": "Bounded local live check"}}).json()  # Bind each conversation's mode once.
                        events: list[str] = []  # Hold only this bounded stream in process memory.
                        with client.stream("POST", f"/threads/{thread['thread_id']}/runs/stream", headers=headers, json={"assistant_id": graph, "input": {"messages": [{"role": "user", "content": prompts[index]}]}, "stream_mode": ["values", "messages-tuple"], "on_disconnect": "continue"}) as streamed:
                            streamed.raise_for_status()  # Require native stream acceptance.
                            for line in streamed.iter_lines():  # Consume the provider-backed response.
                                if time.monotonic() >= deadline:
                                    raise TimeoutError("The bounded live check reached its deadline.")  # Stop the parent on the same bound.
                                events.append(line)  # Do not persist conversation contents.
                        if any(line == "event: error" for line in events):  # Fail honestly on provider or graph errors.
                            raise RuntimeError("A live agent run returned an error.")  # Keep provider diagnostics out of the final artifact.
                        summary["chat_conversations"] += 1  # Count completed real conversations.
                        if index == 0:  # Require real cited document retrieval rather than a generic answer.
                            saved: dict[str, Any] = client.get(f"/threads/{thread['thread_id']}/state", headers=headers).json()["values"]  # Inspect server-saved presentation history.
                            summary["document_search"] = any("Source: saffron-policy.txt" in message.get("sources", []) or any("saffron-policy.txt" in source for source in message.get("sources", [])) for message in saved.get("display_history", []))  # Confirm a successful actual retrieval citation.
                    while time.monotonic() < deadline:  # Allow the existing one-minute delayed memory update.
                        memory: dict[str, Any] = client.get("/api/optimaval/memory", headers=headers).json()  # Viewing memory makes no model call.
                        if any(record["entry_count"] for record in memory["memories"]) and not memory["pending"]:
                            summary["memory_updated"] = True  # Require an accepted reflected preference to finish.
                            break  # Stop after the bounded objective is observed.
                        time.sleep(1)  # Poll only this local read.
                    summary["complete"] = summary["chat_conversations"] == 2 and summary["document_search"] and summary["memory_updated"]  # Report each required verification independently.
        except Exception as error:  # Return a sanitized verification boundary.
            summary["failure_type"] = type(error).__name__  # Never print provider responses or credentials.
        finally:  # Prevent queued provider work from continuing beyond the bounded check.
            if watchdog is not None:  # Release the owned deadline timer before process cleanup.
                watchdog.cancel()  # Do not affect a later process after this check ends.
            if process is not None and process.poll() is None:
                process.terminate()  # Stop this owned smoke-test process only.
                try:
                    process.wait(timeout=10)  # Bound process cleanup.
                except subprocess.TimeoutExpired:
                    process.kill(); process.wait(timeout=5)  # Stop remaining best-effort local jobs at the deadline.
            for name in (business, conversation):  # Recheck destructive cleanup scope.
                assert name.startswith("project_a_test_live_")  # Reject every ordinary local and remote database name.
                admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name)))  # Remove only this run's disposable data.
    summary["model_calls"] = json.loads(counts.read_text(encoding="utf-8"))["model_calls"] if counts.exists() else 0  # Report actual bounded provider invocations.
    (folder / "result.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")  # Keep only sanitized verification results.
    print(json.dumps(summary))  # Never print keys, tokens, passwords, or conversation contents.
    return 0 if summary["complete"] else 2  # Keep incomplete live verification visible.


if __name__ == "__main__":  # Allow an explicit operator invocation from PowerShell.
    raise SystemExit(main())  # Preserve the bounded smoke result.

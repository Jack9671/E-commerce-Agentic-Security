"""Prove local commands cannot silently select the configured remote database."""  # Test isolation before starting external clients.

import os  # Inspect effective process settings.
import sys  # Invoke the local helper with synthetic command arguments.
from pathlib import Path  # Write synthetic environment profiles.
import pytest  # Exercise fail-closed configuration errors.
from serve import configure_environment, local_environment  # Import only the client-free startup helpers.


def test_reload_watches_both_teams_without_watching_environments_or_checks(tmp_path: Path) -> None:  # Exercise the real upstream filter after moving startup to the backend root.
    from uvicorn import Config  # Build reload configuration without starting a server.
    from uvicorn.supervisors.watchfilesreload import FileFilter  # Verify actual nested-path filtering rather than reproducing it.
    from serve import reload_exclusions  # Use the production exclusion list.
    backend: Path = tmp_path / "backend"  # Avoid depending on a particular developer environment or prior wheel build.
    for relative in (".venv-langhost", "agent_workspace", "agent/src", "agent/agent_workspace", "agent/build", "fastapi/src", "fastapi/agent_workspace", "fastapi/build"):  # Represent the directories present when the supervisor starts.
        (backend / relative).mkdir(parents=True, exist_ok=True)  # Create only pytest-owned temporary directories.
    roots: list[Path] = [backend, backend / "agent", backend / "agent/src", backend / "fastapi", backend / "fastapi/src"]  # Include shared files and both team trees.
    config: Config = Config("app:app", reload=True, reload_dirs=[str(backend)], reload_excludes=reload_exclusions(roots))  # Preserve Uvicorn's real path semantics.
    accepts: FileFilter = FileFilter(config)  # Apply the exact filter used by the reload child supervisor.
    for relative in ("serve.py", "agent/src/agent/server.py", "fastapi/src/traditional_api/app.py"):  # Cover shared and independently owned source files.
        assert accepts(backend / relative)  # Reload shared startup and either team's implementation.
    for relative in (".venv-langhost/Lib/site-packages/vendor.py", "agent_workspace/artifacts/generated.py", "agent/agent_workspace/tests/unit/check.py", "fastapi/agent_workspace/tests/unit/check.py", "agent/build/lib/generated.py", "fastapi/build/lib/generated.py"):  # Cover nested tool, test, and build paths.
        assert not accepts(backend / relative)  # Nested tool, test, and build changes must not restart user work.


def profile(path: Path, **changes: str) -> Path:  # Create a minimal synthetic local profile.
    values: dict[str, str] = {"POSTGRES_HOST": "127.0.0.1", "POSTGRES_DB": "project_a_local", "AGENT_DATA_DB": "project_a_local", "PROJECT_A_DISPOSABLE_DB": "project_a_local", "DATABASE_URI": "postgresql+asyncpg://u:p@127.0.0.1:15432/project_a_conversations_local", "REDIS_URI": "redis://127.0.0.1:16379/0"}  # No actual credentials are used.
    values.update(changes)  # Alter one isolation boundary at a time.
    path.write_text("\n".join(f"{key}={value}" for key, value in values.items()), encoding="utf-8")  # Keep fixture data in pytest's temporary directory.
    return path  # Return the selected file explicitly.


@pytest.mark.parametrize("change", [{"POSTGRES_HOST": "db.example.supabase.co"}, {"POSTGRES_DB": "postgres"}, {"AGENT_DATA_DB": "postgres"}, {"PROJECT_A_DISPOSABLE_DB": ""}, {"DATABASE_URI": "postgresql://u:p@db.example.supabase.co/postgres"}, {"REDIS_URI": "redis://redis.example.com/0"}])  # Cover each independently configured target.
def test_rejects_remote_or_unmarked_targets(tmp_path: Path, change: dict[str, str]) -> None:  # Fail before any connection exists.
    with pytest.raises(ValueError, match="loopback"):
        local_environment(profile(tmp_path / "local.env", **change))  # Reject mixed local and remote profiles.


def test_explicit_missing_file_never_falls_back(tmp_path: Path) -> None:  # Protect the existing .env from accidental selection.
    with pytest.raises(FileNotFoundError):
        local_environment(tmp_path / "missing.env")  # Never import the default settings loader.


def test_local_selection_overwrites_inherited_database(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:  # Prevent shell variables from bypassing the validated local file.
    monkeypatch.setattr(os, "environ", dict(os.environ))  # Restore every process variable after this test.
    monkeypatch.setenv("POSTGRES_HOST", "db.example.supabase.co")  # Simulate a production shell.
    monkeypatch.setenv("POSTGRES_PASSWORD", "old-remote-password")  # Ensure absent remote credentials are discarded.
    configure_environment(profile(tmp_path / "local.env"), True)  # Install the validated local profile.
    assert os.environ["POSTGRES_HOST"] == "127.0.0.1"  # The local target must win.
    assert "POSTGRES_PASSWORD" not in os.environ  # An incomplete profile cannot borrow a remote password.
    assert os.environ["PYTHON_DOTENV_DISABLED"] == "1"  # LangHost cannot subsequently read the original .env.


def test_settings_selector_and_secret_literal(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:  # Keep operator files explicit and secret characters intact.
    from traditional_services.settings import load_local_settings  # Reuse the application loader.
    path: Path = tmp_path / "operator.env"  # Avoid touching the checkout configuration.
    path.write_text("TEST_LITERAL=${HOME}\n", encoding="utf-8")  # A dollar expression can be part of a password.
    monkeypatch.delenv("PYTHON_DOTENV_DISABLED", raising=False)  # Enable only the selected test file.
    monkeypatch.setenv("PROJECT_A_ENV_FILE", str(path))  # Select the synthetic operator profile.
    monkeypatch.delenv("TEST_LITERAL", raising=False)  # Ensure the file is read.
    load_local_settings()  # Configure exactly this file.
    assert os.environ.pop("TEST_LITERAL") == "${HOME}"  # Do not expand shell-like password text.
    monkeypatch.setenv("PROJECT_A_ENV_FILE", str(tmp_path / "missing.env"))  # Simulate a typo.
    with pytest.raises(FileNotFoundError):
        load_local_settings()  # Fail rather than reading the existing Supabase file.


def test_deployment_does_not_load_an_unselected_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:  # Deployment must use injected settings unless an operator chooses a file.
    monkeypatch.setattr(os, "environ", {})  # Simulate a clean deployment process.
    path: Path = tmp_path / "unselected.env"  # Model a stray local configuration file.
    path.write_text("POSTGRES_HOST=db.example.supabase.co\n", encoding="utf-8")  # Never connect to this address.
    configure_environment(path, False)  # No PROJECT_A_ENV_FILE was selected.
    assert "POSTGRES_HOST" not in os.environ  # The stray file must not configure database clients.


def test_deployment_rejects_business_conversation_collision(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:  # Prevent the concrete public.store naming conflict.
    monkeypatch.setattr(os, "environ", {"POSTGRES_HOST":"db.example.supabase.co", "POSTGRES_PORT":"5432", "POSTGRES_USER":"postgres", "POSTGRES_DB":"postgres", "DATABASE_URI":"postgresql+asyncpg://postgres:unused@db.example.supabase.co:5432/postgres"})  # Model an accidentally copied business URI.
    with pytest.raises(ValueError, match="separate database"):
        configure_environment(tmp_path / "unused.env", False)  # Fail before constructing any engine.


@pytest.mark.parametrize("action", ["stop", "reset"])  # Both cleanup operations must include the optional application container.
def test_cleanup_includes_optional_app(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, action: str) -> None:  # Regress a real Compose profile cleanup bug.
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "helpers"))  # Load the workspace helper without changing production imports.
    import local_deployment  # Import a command parser that performs no work until main is called.
    commands: list[tuple[str, ...]] = []  # Record operations without starting or deleting containers.
    def capture(*arguments: str) -> None:  # Replace only external Compose execution.
        commands.append(arguments)  # Preserve exact option ordering for the active profile check.
    monkeypatch.setattr(local_deployment, "compose", capture)  # Avoid Docker side effects in unit tests.
    monkeypatch.setattr(local_deployment, "MANIFEST", tmp_path / "demo.json")  # Never remove the ordinary local demonstration manifest.
    monkeypatch.setattr(sys, "argv", ["local_deployment.py", action])  # Select one cleanup path.
    local_deployment.main()  # Exercise the actual command dispatch.
    assert commands and commands[0][:2] == ("--profile", "app")  # A stopped profile must include its app before database removal.
    assert "down" in commands[0]  # Cleanup must stop the named stack.

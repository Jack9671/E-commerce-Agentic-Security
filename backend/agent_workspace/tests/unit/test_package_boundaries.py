"""Verify independent team boundaries and explicit runtime composition."""  # Test architecture rather than implementation formatting.
import ast  # Inspect imports without importing provider clients.
import os  # Build isolated child environments.
from pathlib import Path  # Locate package source roots.
import subprocess  # Verify imports with sibling packages blocked.
import sys  # Reuse the tested interpreter.
import pytest  # Check both team packages independently.

BACKEND: Path = Path(__file__).resolve().parents[3]  # Locate both team packages and shared deployment files.


@pytest.mark.parametrize("team,forbidden", [("agent", ("traditional_", "app", "auth", "serve", "http_settings", "services", "database", "api")), ("fastapi", ("agent", "agent_", "app", "auth", "serve", "http_settings", "services", "database", "api"))])  # Prevent either team from depending on shared composition or legacy imports.
def test_no_cross_team_implementation_imports(team: str, forbidden: tuple[str, ...]) -> None:  # Keep independent development enforceable.
    source: Path = BACKEND / team / "src"  # Select the actual team source root.
    assert source.is_dir()  # A renamed or missing package must never make the check vacuous.
    for path in source.rglob("*.py"):  # Inspect production code only.
        tree: ast.AST = ast.parse(path.read_text(encoding="utf-8"))  # Handle ordinary and dynamically imported skill modules.
        for node in ast.walk(tree):  # Visit nested lazy imports too.
            names: list[str] = [item.name for item in node.names] if isinstance(node, ast.Import) else [node.module or ""] if isinstance(node, ast.ImportFrom) and node.level == 0 else []  # Ignore package-relative imports.
            for name in names:  # Check each imported root.
                root: str = name.split(".")[0]  # Avoid false matches such as langgraph_api.
                assert not any(root == prefix or (prefix.endswith("_") and root.startswith(prefix)) for prefix in forbidden), (path, name)  # Report the exact forbidden dependency.


@pytest.mark.parametrize("team,module,blocked", [("fastapi", "traditional_api.bootstrap", "agent,agent_api,agent_services,agent_database,app,auth,serve,http_settings,langchain,langgraph,langgraph_api,langhost"), ("agent", "agent_api.bootstrap", "traditional_api,traditional_services,traditional_database,app,auth,serve,http_settings")])  # Enforce import independence at runtime too.
def test_team_bootstrap_imports_without_sibling(team: str, module: str, blocked: str) -> None:  # Detect dynamic imports missed by static checks.
    program: str = "import importlib.abc,sys\nclass Block(importlib.abc.MetaPathFinder):\n def find_spec(self,fullname,path=None,target=None):\n  if fullname.split('.')[0] in sys.argv[2].split(','): raise ImportError('Forbidden dependency: '+fullname)\nsys.meta_path.insert(0,Block())\n__import__(sys.argv[1])\nprint('Independent import passed')"  # Run a real package import with forbidden names unavailable.
    environment: dict[str, str] = {**os.environ, "PYTHON_DOTENV_DISABLED": "1", "LANGSMITH_TRACING": "false"}  # Never load operator secrets in a boundary test.
    result: subprocess.CompletedProcess[str] = subprocess.run([sys.executable, "-I", "-c", program, module, blocked], env=environment, text=True, capture_output=True, timeout=45)  # Isolate the working directory and inherited Python path.
    assert result.returncode == 0, result.stderr  # Require the standalone package to load normally.


def test_composition_imports_only_public_team_entrypoints() -> None:  # Prevent shared startup from reaching into team-owned services.
    public: set[str] = {"agent_api.bootstrap", "agent_api.agent_auth", "traditional_api.bootstrap"}  # Publish bootstrap and native authentication contracts only.
    for filename in ("app.py", "auth.py", "serve.py", "http_settings.py"):  # Inspect every shared deployment module.
        path: Path = BACKEND / filename  # Keep composition as root files rather than another package.
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):  # Include startup's lazy imports.
            imports: list[str] = [alias.name for alias in node.names] if isinstance(node, ast.Import) else [f"{node.module}.{alias.name}" for alias in node.names] if isinstance(node, ast.ImportFrom) and node.module in {"agent_api", "traditional_api"} else [node.module or ""] if isinstance(node, ast.ImportFrom) else []  # Normalize direct imports and from-package bootstrap imports.
            for name in imports:  # Leave standard libraries and neutral dependencies unrestricted.
                if name.startswith(("agent", "traditional")):  # Check owned package namespaces.
                    assert name in public, (path, name)  # Require a deliberate published integration interface.


@pytest.mark.parametrize("configuration,dependencies", [("agent/src/agent_api/langgraph.json", ["."]), ("langgraph.json", ["./agent", "./fastapi"])])  # Exercise standalone and combined launch modes.
def test_native_configuration_is_valid(configuration: str, dependencies: list[str]) -> None:  # Validate using the same pinned parser as the actual CLI.
    from langgraph_cli.config import validate_config_file  # Keep published configuration requirements under regression coverage.
    result = validate_config_file(BACKEND / configuration)  # Read only paths and configuration without importing provider clients.
    assert result["dependencies"] == dependencies  # Resolve only each configuration's explicit team dependencies.
    assert set(result["graphs"]) == {"agent_with_security_control", "agent_without_security_control"}  # Preserve existing native graph identifiers.


def test_composed_lifespans_run_once(monkeypatch: pytest.MonkeyPatch) -> None:  # Avoid duplicate resource ownership when registering routes.
    from importlib import import_module  # Resolve actual package modules rather than exported app objects.
    from fastapi.testclient import TestClient  # Exercise the combined startup and shutdown.
    combined = import_module("app")  # Use the production root composition file.
    traditional = import_module("traditional_api.app")  # Patch only cleanup for the test.
    agent = import_module("agent_api.app")  # Keep the two owners distinct.
    calls: list[str] = []  # Record the observable shutdown order.
    monkeypatch.setenv("APP_JWT_SECRET", "synthetic-signing-key-with-at-least-32-bytes")  # Supply synthetic configuration only.
    monkeypatch.setattr(traditional, "close_resources", lambda: calls.append("traditional"))  # Observe one traditional shutdown.
    monkeypatch.setattr(agent, "close_resources", lambda: calls.append("agent"))  # Observe one agent shutdown.
    with TestClient(combined.app) as client:  # Enter the actual combined lifespan.
        assert client.get("/api/health").status_code == 200  # Require startup without provider calls.
    assert calls == ["agent", "traditional"]  # Drain accepted work before closing commerce pools, exactly once.


def test_team_folder_does_not_shadow_fastapi_framework() -> None:  # Protect the framework import after renaming the team folder.
    import fastapi  # Import the installed framework through ordinary Python resolution.
    assert fastapi.__file__ is not None  # Require a regular installed package rather than a namespace directory.
    assert not Path(fastapi.__file__).resolve().is_relative_to(BACKEND / "fastapi")  # Resolve the framework outside the team project.
    assert callable(fastapi.FastAPI)  # Require the actual public application constructor.

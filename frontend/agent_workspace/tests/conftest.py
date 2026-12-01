"""Share guarded backend fixtures when the browser suite is selected alone."""  # Never duplicate database setup logic.

import importlib.util  # Load the authoritative fixture module by its checked-in path.
from pathlib import Path  # Resolve this checkout independently of the shell directory.
from types import ModuleType  # Type the loaded fixture module.

ROOT: Path = Path(__file__).resolve().parents[3]  # Locate the repository root from frontend/agent_workspace/tests.
spec = importlib.util.spec_from_file_location("project_a_browser_database_fixtures", ROOT / "backend/agent_workspace/tests/conftest.py")  # Reuse the explicit loopback/disposable guard.
assert spec is not None and spec.loader is not None  # Require the existing backend fixture module.
module: ModuleType = importlib.util.module_from_spec(spec)  # Construct the module without selecting any live configuration.
spec.loader.exec_module(module)  # Install the same provider/dotenv isolation used by backend tests.
database = module.database  # Register the canonical guarded database fixture for standalone browser selection.
accounts = module.accounts  # Register synthetic account setup rather than creating competing seed logic.

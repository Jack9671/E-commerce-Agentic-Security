# Traditional package checks

Run from the repository root after installing this package and its development dependencies:

```powershell
& backend/.venv-langhost/Scripts/python.exe -m pytest -c backend/fastapi/pyproject.toml backend/fastapi/agent_workspace/tests -q # Run this package's independent contract checks.
```

These checks do not require the other team's package or a running database. Use the [shared guarded runner](../../agent_workspace/TESTING.md) for real database operations and combined LangHost checks. Never select cloud or ordinary local records for write tests.

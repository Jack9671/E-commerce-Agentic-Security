# Agent package checks

Run from the repository root after installing this package and its development dependencies:

```powershell
& backend/.venv-langhost/Scripts/python.exe -m pytest -c backend/agent/pyproject.toml backend/agent/agent_workspace/tests -q # Run this package's independent contract checks.
```

These checks do not require the other team's package or a running database. Use the [shared guarded runner](../../agent_workspace/TESTING.md) for real database operations and combined LangHost checks. Never select cloud or ordinary local records for write tests.

[Geoapify unit checks](tests/unit/test_geocoding.py) use HTTPX mock transport and cover normalization, authentication, strict coordinate validation, provider error categories, no retries, and credential-safe logging. Run `python -m pytest -c backend/agent/pyproject.toml backend/agent/agent_workspace/tests/unit/test_geocoding.py -q` from the repository root. They use no real provider or database.

The explicit [live smoke](tests/smoke/check_geoapify.py) makes one lookup for a public Hanoi landmark through the production adapter: `backend/.venv-langhost/Scripts/python.exe backend/agent/agent_workspace/tests/smoke/check_geoapify.py --env-file backend/.env.local`. It reads only the selected profile's Geoapify key, prints only normalized public landmark data, and consumes one live request. A live lookup passed locally; cloud injection, production HTTPS, and real-device accuracy remain separate checks.

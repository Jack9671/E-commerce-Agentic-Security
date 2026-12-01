# Traditional API team

This package owns storefront and compatibility endpoints, account registration/login, commerce transactions, and its database adapters. Read the [backend guide](../README.md) and [team workspace](agent_workspace/AGENTS.md).

Install this package with `[dev]` for independent development. Start `python -m traditional_api.serve --env-file <explicit-local-profile> --port 8000`. LangHost and model-provider packages are unnecessary for this workflow. Never import agent implementation modules or the root composition files.

The public composition contract is [bootstrap.py](src/traditional_api/bootstrap.py). Authentication verifies the agreed bearer contract and reads current identity from the centralized database. New tests belong under this package's `agent_workspace`; shared-schema races use the shared backend workspace.

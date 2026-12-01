# Agent team

This package owns native graph factories, authentication, middleware, tools, memory, documents, diagnostics, and its database adapters. Read the [backend guide](../README.md) and [team workspace](agent_workspace/AGENTS.md).

Install this package with `[server,dev]` and the existing LangHost constraints for independent development. Start `python -m agent_api.serve --local --port 2025`. Only the centralized schema and bearer contract are shared with the traditional team. Never import traditional implementation modules or the root composition files.

The public composition contract is [bootstrap.py](src/agent_api/bootstrap.py). [langgraph.json](src/agent_api/langgraph.json) is the standalone native configuration. Existing graph identifiers and saved-state field names remain stable. New tests belong under this package's `agent_workspace`; cross-package tests use the shared backend workspace.

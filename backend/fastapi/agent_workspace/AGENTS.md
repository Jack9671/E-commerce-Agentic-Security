# Traditional team workspace

**Table of Contents**

- 1. Ownership
- 2. Checks

## 1. Ownership

Read the [shared backend map](../../agent_workspace/AGENTS.md) and [package guide](../../README.md). Production implementation belongs in this package's `src` directory. Never import the other team's implementation or the root composition files. Both teams consume the centralized schema in the repository's SQL scripts.

## 2. Checks

Put package-specific tests under this workspace's `tests/unit`, `tests/integration`, or `tests/smoke`; generated outputs belong under ignored `artifacts`. Cross-package and shared-schema checks remain in the [integration workspace](../../agent_workspace/TESTING.md).

Example: a traditional request-model change gets a focused local contract test here; a schema change also runs both teams' checks.

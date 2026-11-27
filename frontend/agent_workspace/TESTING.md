# Frontend testing guide

**Table of Contents**

- 1. Placement
- 2. Reuse and execution

## 1. Placement

Follow the [root rules](../../AGENTS.md) and [frontend map](AGENTS.md). All future agent-written frontend testing code belongs here, including permanent regression tests, exploratory checks, and browser automation scripts.

| Workspace-relative path | Contents |
| --- | --- |
| `tests/unit` | Isolated UI logic and component tests |
| `tests/integration` | Feature/API integration and end-to-end checks |
| `tests/smoke` | Minimal render, startup, or browser checks |
| `fixtures` | Small synthetic UI/API inputs |
| `helpers` | Shared testing and browser utilities |
| `artifacts` | Disposable screenshots, traces, reports, and logs; ignored by Git |

Create directories when useful files are added. Keep reusable tests, helpers, and synthetic fixtures visible to Git.

Example: place a future refund-screen render check under `tests/smoke`, and save its disposable screenshots under `artifacts`.

## 2. Reuse and execution

Frontend source, manifests, build tooling, and a test runner are not implemented yet. Do not invent a framework or claim a test command works.

When introducing checks, document the actual working directory, runtime, command, prerequisites, and output location here. Configure the selected runner to discover this workspace. Separate checks that need a running backend or external browser service from isolated local checks.

Use descriptive names, shared helpers only when useful, and minimal synthetic fixtures. Keep secrets, personal data, and production responses out of saved tests/artifacts. After verified work, update the frontend map and consolidate changed guidance in place.

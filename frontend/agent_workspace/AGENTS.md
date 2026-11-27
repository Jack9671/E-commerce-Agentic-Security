# Frontend map

**Table of Contents**

- 1. Current state
- 2. Route frontend work
- 3. Maintain this workspace

## 1. Current state

Follow the [root guidance](../../AGENTS.md). The inspected [frontend directory](../) contains only this agent workspace. Application source, dependency manifests, UI entry points, build tooling, and a frontend test runner are not present. No frontend framework or backend/frontend application contract is implemented here yet.

Do not infer a working frontend from preferences or older project versions. Verify the directory again before adding or documenting features.

## 2. Route frontend work

| Task | Starting point |
| --- | --- |
| Add a frontend feature | Inspect current frontend contents, then select the implementation within the user's task |
| Connect a backend feature | [Backend map](../../backend/agent_workspace/AGENTS.md), then the relevant source; confirm the actual interface |
| Add or run frontend checks | [Testing guide](TESTING.md) |
| Update onboarding memory | This map, then a focused topic note only when implemented features justify one |

Example: when a refund screen is implemented, add its entry-point/source links here and document the actual backend request and response contract in both maps. Until then, do not invent routes or commands.

## 3. Maintain this workspace

- Keep all future agent-written frontend tests here, including permanent regression tests. Follow [TESTING.md](TESTING.md).
- After verified implementation, add a source map identifying UI entry points, feature ownership, configuration, interfaces, and relevant test locations.
- Introduce a `memory` topic note only when detail would make this map too long. Link every note from this map and link its claims to source.
- Consolidate changed facts in place, remove stale descriptions, and update both maps for shared contracts. Follow the root memory rules; never add secrets, personal data, full logs, or temporary task status.
- Keep disposable outputs under ignored `artifacts` and reusable tests/fixtures visible to Git.

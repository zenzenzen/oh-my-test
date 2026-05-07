# Attribution

`oh-my-test` is a new MIT-licensed package authored by Johnson.

The initial product direction was developed in this local workspace from:

- [`intent.md`](intent.md) — product purpose, non-goals, and success criteria.
- [`ubiquitous_language.md`](ubiquitous_language.md) — project vocabulary and naming contract.
- [`SPEC.md`](SPEC.md) — technical specification, API surface, build phases, and acceptance gates.
- The local runbook system at `/Users/dev/ai-gen-tooling/runbooks`, used as process guidance for multi-agent coordination.
- The local load-ego game-plan materials at `/Users/dev/ai-gen-tooling/load-ego/overlays/ai-gen-studio/game-plan`, used as process guidance for selecting the MVP Product Build runbook and role model.

No third-party implementation code has been copied into this repository at setup time.
If future work imports or adapts third-party code, that change must preserve the original license notice and add a specific attribution entry here.

## Process Sources

The repository setup and implementation plan intentionally borrow workflow ideas from the local runbook and load-ego materials:

- append-only run ledgers for long-running work
- scoped handoff packets between agents
- independent review/QA roles
- merge commits for large-task boundaries
- evidence-first readiness checks

These are process conventions, not bundled product dependencies.

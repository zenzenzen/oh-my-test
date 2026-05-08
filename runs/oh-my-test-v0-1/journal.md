# oh-my-test v0.1 Run Journal

This journal is the durable coordination trail for the first product build.
It follows the local runbook convention: concise entries, explicit gates, and
evidence before readiness claims.

## Entries

### RJ-0001 — Repository Created

- Branch: `main`
- Commit: docs import root commit
- Scope: imported `README.md`, `SPEC.md`, `intent.md`, and `ubiquitous_language.md`
- Evidence: repository initialized with docs-only baseline
- Next: add license, attribution, collaboration workflow, then implementation branches

### RJ-0002 — License And Attribution

- Branch: `pr/license-attribution`
- Scope: MIT license and attribution note
- Evidence: merged to `main` with `merge: pr/license-attribution`
- Risk: no hosted remote yet, so PR comments are local merge messages for now

### RJ-0003 — Collaboration Workflow

- Branch: `pr/collaboration-workflow`
- Scope: contribution workflow, local PR template, gitignore, and run journal
- Gate: repository is ready for phase-scoped implementation branches

### RJ-0004 — Phase 0 Scaffold

- Branch: `pr/phase-0-scaffold`
- Scope: packaging metadata, manifest, helper scripts, importable package stub, CLI version stub
- Evidence: `uv run --python 3.12 oh-my-test --version` returned `oh-my-test, version 0.1.0`
- Gate: Phase 0 skeleton is ready for Phase 1 theming foundation work

### RJ-0005 — Phase 1 Theming Foundation

- Branch: `pr/phase-1-theming`
- Scope: config dataclasses, packaged default/bold-debug TOML, token catalog validation, and minimal `doctor --style`
- Evidence: `uv run --python 3.12 --extra dev pytest -q` passed; `uv run --python 3.12 --extra dev oh-my-test doctor --style bold-debug` exited 0 with every catalog entry resolved
- Risk: `SPEC.md` §1 still shows top-level `configs/`; runtime configs live under `src/oh_my_test/configs/` to match package data

### RJ-0006 — Phase 2 Parser

- Branch: `pr/phase-2-parser`
- Scope: record dataclasses, nested JSON unwrapping, HTTP failure canonicalization, traceback parsing, NetSuite fixture and parser golden
- Evidence: `uv run --python 3.12 --extra dev pytest -q` passed; `uv run --python 3.12 --extra dev ruff check .` passed
- Gate: NetSuite golden must include `HttpFailure` plus surrounding `TracebackData` with user frame marked

### RJ-0007 — Phase 3 Plain-Text Primitives

- Branch: `pr/phase-3-primitives`
- Scope: ASCII renderer, public primitive re-exports, fixed-width primitive snapshots, and mixed-record render coverage
- Evidence: `uv run --python 3.12 --extra dev pytest -q` passed twice; `uv run --python 3.12 --extra dev ruff check .` passed
- Gate: deterministic plain-text snapshots under `tests/snapshots/ci/`

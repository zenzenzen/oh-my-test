# Contributing

`oh-my-test` is intentionally small in module count and strict in review flow.
Large tasks should move through many small commits, explicit review comments,
and PR-style merge commits rather than one opaque drop.

## Large Task Workflow

1. Start from `main` and create a branch named `pr/<scope>`.
2. Write down the active intent before editing code.
3. Keep commits narrow enough that each one can be reviewed by itself.
4. Use commit bodies for review comments, evidence, and tradeoffs.
5. Merge with `--no-ff` so large-task boundaries remain visible in history.
6. Do not start the next implementation phase until the current phase gate passes.

## Required Review Comment Shape

Every PR-style branch should leave a concise trail:

- Scope: what changed.
- Evidence: commands run, snapshots generated, or visual artifacts reviewed.
- Risks: what remains uncertain.
- Gate: which spec phase or acceptance criterion this branch satisfies.

## Phase Gates

The build phases in [`SPEC.md`](SPEC.md) are authoritative. In particular:

- `default.toml` is the data anchor.
- `bold-debug.toml` is the visual anchor.
- Phase 4 visual parity blocks later bridge, CLI, Markdown, and final style work.
- QA/review must be independent from the implementation role for meaningful changes.

## Local PR-Style Merges

Until this repository has a GitHub remote, local branches stand in for PRs.
Use merge commits like:

```bash
git checkout main
git merge --no-ff pr/<scope> \
  -m "merge: pr/<scope>" \
  -m "PR-style merge for <purpose>. Evidence: <commands/artifacts>."
```

When a remote exists, keep the same discipline in hosted PR comments and merge
descriptions.

# oh-my-test

![oh-my-test: Make Python test and debug output easier to read.](.github/branding/banner.jpg)

> A drop-in formatter for Python test, debug, and agent-facing terminal output.

`oh-my-test` exists because real integration failures often arrive as one
giant, double-escaped log line. The useful facts are there, but humans and
agents both waste time unpacking them.

The goal is simple: turn existing Python log output into terminal-readable and
agent-readable artifacts without forcing call sites to adopt a new logging API.

```python
import oh_my_test

oh_my_test.install()  # planned public runtime integration
```

That one-liner is the north star. Existing `logger.info(...)`,
`logger.debug(...)`, stdlib logging, loguru, and print-style output should keep
working; `oh-my-test` is the rendering layer on top.

## What It Values

`oh-my-test` is built around a few hard preferences:

- **Drag-and-drop integration.** If users need to rewrite every logging call,
  the package has failed.
- **Readable terminal artifacts.** Error summaries should expose `status`,
  `code`, `path`, and `detail` without regex gymnastics.
- **Agent-readable structure.** Output should have stable delimiters,
  predictable key/value blocks, and deterministic plain-text snapshots.
- **Fewer, larger modules.** The package favors a small source tree that can be
  read top-to-bottom: parser, renderer, bridge, CLI.
- **Configs carry the personality.** Visual and structural style belongs in
  TOML where possible, not scattered through Python.
- **Predictable degradation.** No TTY, missing loguru, unknown width, or failed
  install should not be enough to crash the caller's program.

## Current Status

The project is in v0.1 implementation, with Spec Phases 1-3 complete:

- Phase 1: theming foundation, `default` and `bold-debug` configs, token
  catalog validation, minimal `doctor --style`.
- Phase 2: parser records, nested JSON unwrapping, HTTP failure detection,
  traceback parsing, and a NetSuite failure golden fixture.
- Phase 3: plain ASCII renderer primitives and deterministic snapshot tests.

Not implemented yet:

- `oh_my_test.install()`, `uninstall()`, and `installed()`
- runtime bridges for loguru, stdlib logging, and print capture
- full CLI commands: `demo`, `render`, `wrap`, full `doctor`
- Markdown sidecars
- final `ci` and `agent` style configs
- `bold-debug` ANSI visual parity

## Install

For local CLI use from this checkout:

```bash
uv tool install /Users/dev/ai-gen-tooling/oh-my-test --python 3.12 --reinstall
```

For development:

```bash
cd /Users/dev/ai-gen-tooling/oh-my-test
uv run --python 3.12 --extra dev pytest -q
```

The current CLI surface is intentionally small:

```bash
uv run --python 3.12 --extra dev oh-my-test doctor --style bold-debug
```

## Python Surface Today

The package currently exports renderer primitives:

```python
import oh_my_test

oh_my_test.badge
oh_my_test.frame
oh_my_test.kv_block
oh_my_test.payload_block
oh_my_test.tracelog
```

Implementation details live behind dotted module paths:

- `oh_my_test.config`
- `oh_my_test.parser`
- `oh_my_test.core`

## What It Is Not

`oh-my-test` is deliberately not:

- a replacement for `logging` or `loguru`
- a pytest replacement or test runner
- a structured logging schema
- a telemetry pipeline
- a web framework
- a plugin marketplace or renderer ecosystem

It pairs with existing tools. It does not try to own the whole stack.

## Reading Order

If you are picking up the project cold, read:

1. [`intent.md`](intent.md) — purpose, values, non-goals, and success criteria.
2. [`ubiquitous_language.md`](ubiquitous_language.md) — project vocabulary.
3. [`SPEC.md`](SPEC.md) — technical spec and phase gates.
4. [`runs/oh-my-test-v0-1/journal.md`](runs/oh-my-test-v0-1/journal.md) —
   implementation history and gate evidence.

## Development Checks

```bash
uv run --python 3.12 --extra dev pytest -q
uv run --python 3.12 --extra dev ruff check .
uv run --python 3.12 --extra dev oh-my-test doctor --style bold-debug
```

## License

MIT.

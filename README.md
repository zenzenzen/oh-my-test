# oh-my-test

> Drop-in opinionated terminal formatter for Python tests, debug runs, and
> agent-readable output. Overloads existing `loguru` and `logging` calls
> without touching call sites — fill-in-the-blanks formatting for both
> humans and agents.

**Status:** v0.1 spec, pre-implementation.

## What it does

You add one line to your process startup:

```python
import oh_my_test; oh_my_test.install()
```

…and your existing `logger.info(...)` calls — the ones currently emitting
walls of escaped JSON — start rendering as framed error summaries, aligned
KV blocks, focused tracebacks, and structured payload dumps. No call-site
changes. No new logging API.

`oh-my-test` is the rendering layer that turns this:

```
[debug] post.fail: {"error": "NetSuite request failed with status 400: {\"type\":\"https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.1\",\"title\":\"Bad Request\",\"status\":400,\"o:errorDetails\":[{\"detail\":\"Error while accessing a resource…
```

…into this:

```
─────────────────────────────────────────────────────────────────
  CRITICAL ERROR SUMMARY
─────────────────────────────────────────────────────────────────

  exception : bps.sdks.netsuite.exceptions.NetsuiteResponseError

  failure #1
    method  : POST
    url     : https://8296871-sb1.suitetalk.api.netsuite.com/.../!transform/invoice
    status  : 400
    title   : Bad Request
    code    : USER_ERROR
    path    : item.items[0]
    detail  : Error while accessing a resource. You have entered an
              Invalid Field Value 682 for the following field: item.
```

## Reading order

If you are picking this project up cold, read in this order:

1. **[`intent.md`](intent.md)** — why the package exists, what it refuses to
   become, and the design principles.
2. **[`ubiquitous_language.md`](ubiquitous_language.md)** — the vocabulary
   used everywhere else. Don't skip; the names matter.
3. **[`SPEC.md`](SPEC.md)** — full technical spec: module layout, public
   API, parser/renderer behavior, configs, CLI, packaging.

These three files are the source of truth. The implementation must conform
to them; if there is a conflict, the spec wins and the code gets fixed.

## Status

Pre-implementation. The repo currently contains:

- ✅ `intent.md`
- ✅ `ubiquitous_language.md`
- ✅ `SPEC.md`
- ✅ `README.md` (this file)
- ⏳ `pyproject.toml`, `src/oh_my_test/`, `tests/`, `configs/` — not yet built

Build order is fully specified in [`SPEC.md` §16](SPEC.md). The summary:

1. **Skeleton** — repo layout, stub modules, `pyproject.toml`.
2. **Theming foundation** — `config.py`, `configs/default.toml` (data
   anchor), and `configs/bold-debug.toml` (visual anchor — the screenshot).
3. **Parser** — Records, detection, JSON unwrap. NetSuite fixture parses
   to the golden Record list.
4. **Primitives in plain text** — `core.py` rendered through `ci` style
   only. Validates structure without color review.
5. **bold-debug visual parity** — _the load-bearing milestone_. The
   NetSuite fixture, rendered with `bold-debug`, must visually match the
   screenshot in `intent.md` §1. Phases 6–9 do not begin until this gate
   passes.
6. **Bridges** — loguru / stdlib / print integrations.
7. **CLI** — `demo`, `render`, `wrap`, `doctor`.
8. **Markdown sidecar.**
9. **`ci` and `agent` styles** — final palette variants; full snapshot
   grid green.

`bold-debug` is the **design anchor**; `default` is the **data anchor**.
When in doubt, that distinction decides which file to update.

## Install (once implemented)

```bash
# Recommended: uv tool install for global CLI
uv tool install /Users/dev/ai-gen-tooling/oh-my-test --python 3.12 --reinstall

# Editable dev install
cd /Users/dev/ai-gen-tooling/oh-my-test
python3.12 -m venv .venv && source .venv/bin/activate
python -m pip install -e '.[loguru,dev]'
```

## Why "oh-my-test"

The name riffs on `oh-my-zsh` — same drag-and-drop, same opinionated
defaults, same "you can edit the configs but you mostly won't need to".
Targeting test/debug/agent output, not shell prompts.

## License

MIT.

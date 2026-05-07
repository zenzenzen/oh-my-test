# intent.md — `oh-my-test`

> Why this package exists, what it must do, and (just as importantly) what it must
> never become.

## 1. Origin Story

Every Python integration we touch — NetSuite, internal SDKs, scraped vendor APIs
— eventually produces a wall of unreadable terminal output that looks like this:

```
[debug] post.fail: {"error": "NetSuite request failed with status 400: {\"type\":\"https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.1\",\"title\":\"Bad Request\",\"status\":400,\"o:errorDetails\":[{\"detail\":\"Error while accessing a resource. You have entered an Invalid Field Value 682 for the following field: item.\",\"o:errorPath\":\"item.items[0]\",\"o:errorCode\":\"USER_ERROR\"}]}\n", "object_name": "service_invoice", "reason": "post_failed"}
```

A human can eventually parse it. An agent eventually parses it. Both burn
tokens, eyeballs, and time doing it. The information is _all there_ — it is
just packed into a single line and double-escaped.

`oh-my-test` is the opinionated rendering layer that turns that line into:

```
─────────────────────────────────────────────────────────────────────────────
  CRITICAL ERROR SUMMARY
─────────────────────────────────────────────────────────────────────────────

  exception : bps.sdks.netsuite.exceptions.NetsuiteResponseError

  failure #1
    method  : POST
    url     : https://8296871-sb1.suitetalk.api.netsuite.com/.../!transform/invoice
    status  : 400
    title   : Bad Request
    code    : USER_ERROR
    path    : item.items[0]
    detail  : Error while accessing a resource. You have entered an Invalid
              Field Value 682 for the following field: item.
```

…with no wrapper code at the call site. Just `import oh_my_test; oh_my_test.install()`.

## 2. Mission Statement

**`oh-my-test` is a drop-in formatter that turns existing Python log output
into terminal-readable and agent-readable artifacts, without requiring any
change to call sites.**

Three audiences, one rendering surface:

| Audience           | Wants                                                      |
| ------------------ | ---------------------------------------------------------- |
| **Human at TTY**   | Color, alignment, scannable badges, framed error summaries |
| **Agent at TTY**   | Stable section delimiters, predictable key:value blocks    |
| **CI / log files** | Plain ANSI-stripped text, deterministic snapshot output    |

All three are produced by the same primitives — only the active **style** and
**context** differ.

## 3. Non-Goals

`oh-my-test` is _not_ and will _never_ be:

1. **A replacement for `loguru` or `logging`.** It is a sink/adapter that sits
   on top of them. Existing `logger.info(...)` calls keep working unchanged.
2. **A test runner.** The name implies testing-friendly output; it does not
   imply pytest replacement. It pairs with pytest, never replaces it.
3. **A structured-logging schema.** It does not impose JSON-log-shape on call
   sites. It accepts whatever the caller already emits and renders it.
4. **A telemetry pipeline.** No metrics, no traces, no remote shipping.
5. **A web framework.** No middleware, no ASGI hooks. Pure stdout rendering.
6. **An Atlas dependency.** This package lives at `~/ai-gen-tooling/oh-my-test`
   and is consumed by Atlas (and others) as an external tool. Atlas code is
   not modified by this project.

## 4. Design Principles

### 4.1 Drag-and-drop or it doesn't ship
The single most important property is **zero call-site change**. If a user
must rewrite their `logger.info(...)` calls, the package has failed. The user
should be able to:

```python
# Add ONE line at process start. That is the entire integration surface.
import oh_my_test; oh_my_test.install()
```

…and immediately see existing INFO-level logs rendered as structured blocks
when the payload is JSON-shaped, with tracebacks and HTTP errors framed.

### 4.2 Lower cognitive load over modular elegance
We deliberately reject the impulse to split the package into 20 micro-modules
(`primitives/badge.py`, `primitives/divider.py`, `primitives/box.py`, …). An
agent maintaining this code reads files top-to-bottom; small modules force
graph traversal. We bias toward **fewer, larger, single-responsibility files**:

- `core.py` holds every formatting primitive — badges, dividers, frames, K/V
  blocks, payload renderers, error panels, traceback formatters. One file,
  ~800 lines, fully greppable.
- `parser.py` holds every input-detection routine — "is this a traceback?",
  "is this an HTTP error envelope?", "is this a JSON-string-inside-a-dict?".
  One file, ~400 lines.
- `bridge.py` holds every logger integration — `loguru` interception,
  `logging` handler replacement, `print()` capture. One file, ~300 lines.

A new contributor (human or agent) can read four files and understand the
entire package. This is the cognitive-load contract.

### 4.3 The configs *are* the personality
The package ships four config files (`default`, `bold-debug`, `ci`, `agent`).
These are not "examples"; they are first-class deliverables. Anyone who wants
a different aesthetic edits TOML, not Python.

### 4.4 Idempotent install
Calling `oh_my_test.install()` twice must be a no-op. Calling
`oh_my_test.uninstall()` must restore the original handlers byte-for-byte.
This is a hard requirement because users will call `install()` from
notebooks, fixtures, and entry points without coordination.

### 4.5 Predictable degradation
- No TTY → strip ANSI automatically.
- Width unknown → fall back to 80 columns.
- Loguru not installed → still works on stdlib `logging`.
- Stdlib logging not configured → still works on direct `print()` capture.
- `oh_my_test.install()` fails → emit one warning to stderr, never raise.

The package must never be the reason a script crashes.

### 4.6 JSON-string-inside-a-dict-inside-a-string is normal
Real logs contain horrors like
`{"error": "request failed: {\"detail\":\"...\"}"}`. The parser must
recursively unwrap nested JSON-as-string until it bottoms out, and the
formatter must render the result as if it had been a clean dict from the
start. This is the single most valuable transformation the package performs.

## 5. Success Criteria

We will know this package is good when:

1. A user can drop it into an existing repo with one import line and see
   immediate value on the next run, without touching any call site.
2. The same input produces identical output across `default`, `bold-debug`,
   `ci`, and `agent` styles — they differ only in glyphs and color, never in
   structure or content.
3. An agent reading rendered output extracts `status`, `code`, `path`, and
   `detail` from an error summary in one parse pass, with no regex
   gymnastics.
4. The package's own source can be fully understood by reading four `.py`
   files: `core.py`, `parser.py`, `bridge.py`, `cli.py`.
5. `oh-my-test doctor` clearly reports terminal capability, active config,
   and integration status without the user reading any docs.

## 6. Anti-Goals (things we explicitly refuse to build)

- Plugin systems for custom renderers (configs cover the legitimate cases).
- Theme marketplaces.
- Live log tailing / TUI dashboards (use `rich.live` directly if needed).
- Bidirectional log shipping to remote services.
- A "Pythonic DSL" for building reports — TOML config + the four CLI
  subcommands cover all sane use cases.
- Per-call-site decorators (`@oh_my_test.format`) — defeats the drag-and-drop
  contract.

If a feature request matches one of these, the answer is "no" and the user
is pointed to the existing primitive that already covers their case.

## 7. Out of Scope For v0.1

- Windows ANSI support beyond what `colorama` provides automatically.
- Non-Python loggers (no Go/JS bridge — call those tools from Python and
  capture stdout).
- Localization (English-only error labels in v0.1).
- Async-first APIs (the rendering surface is synchronous; loguru's async sink
  remains async).

These may land in v0.2+. They are documented here so reviewers do not
mistake omission for oversight.

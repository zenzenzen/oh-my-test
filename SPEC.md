# SPEC.md — `oh-my-test` Technical Specification

**Status:** Draft v0.1
**Owner:** Johnson
**Related docs:** [`intent.md`](intent.md), [`ubiquitous_language.md`](ubiquitous_language.md)

> Read the two related docs before this one. This file assumes the
> vocabulary in `ubiquitous_language.md` and the boundaries in `intent.md`.

---

## 1. Repository Layout

```
oh-my-test/
├── intent.md
├── ubiquitous_language.md
├── SPEC.md                       # this file
├── README.md
├── CLAUDE.md                     # written before first session
├── pyproject.toml
├── MANIFEST.in
├── LICENSE
│
├── src/
│   └── oh_my_test/
│       ├── __init__.py           # public API (install, uninstall, render, …)
│       ├── core.py               # Renderer + every formatting primitive
│       ├── parser.py             # Parser + Record dataclasses
│       ├── bridge.py             # LoguruBridge + StdlibBridge + PrintBridge
│       ├── config.py             # TOML loading, Style, Theme, Context
│       ├── cli.py                # Click/argparse entrypoint
│       └── _styles_data.py       # Generated lookup tables (one Token-kind → ANSI map)
│
├── configs/
│   ├── default.toml
│   ├── bold-debug.toml
│   ├── ci.toml
│   └── agent.toml
│
├── examples/
│   ├── netsuite_failure.json     # the failure shown in intent.md
│   ├── traceback_capture.txt
│   ├── multiline_phase_log.txt
│   └── nested_payload.json
│
├── scripts/
│   ├── install.sh                # uv tool install one-liner wrapper
│   └── oh-my-test.sh             # optional shell helper for `wrap`
│
└── tests/
    ├── conftest.py               # ANSI-stripping fixtures, snapshot helpers
    ├── test_parser.py
    ├── test_renderer_primitives.py
    ├── test_renderer_snapshots.py
    ├── test_bridge_loguru.py
    ├── test_bridge_stdlib.py
    ├── test_cli_demo.py
    ├── test_cli_render.py
    ├── test_cli_wrap.py
    └── snapshots/                # frozen ASCII outputs per (style, fixture)
```

**Module count is intentionally small.** Five `.py` files in `src/oh_my_test/`
plus a generated lookup table. This is the cognitive-load contract from
`intent.md` §4.2 made concrete. Do not split `core.py` into 12 primitive
files. Do not split `parser.py` per record type. Bigger files, fewer of them.

---

## 2. Public API Surface

The entire integration surface that consumers see:

```python
import oh_my_test

# 1. The drag-and-drop one-liner
oh_my_test.install()

# 2. Targeted install (rare)
oh_my_test.install(
    style="bold-debug",          # or a Style object
    context="debug",
    bridges=("loguru", "stdlib"), # subset of {"loguru","stdlib","print"}
    width=120,
    markdown_out="run.md",
)

# 3. Reverse it
oh_my_test.uninstall()

# 4. One-shot render — does not touch global state
oh_my_test.render(payload, style="ci")          # returns a str
oh_my_test.render(payload, style="ci", out=sys.stderr)  # writes and returns None

# 5. Context manager form
with oh_my_test.installed(style="agent"):
    do_things_that_log()

# 6. Programmatic primitives (escape hatch — call sites can opt in if desired)
from oh_my_test import frame, badge, kv_block, payload_block, tracelog
print(frame("CRITICAL ERROR SUMMARY", body=tracelog(exc)))
```

That is the complete v0.1 public surface. Six functions plus the primitives
re-exported at package root. Anything else lives behind dotted module paths
(`oh_my_test.core.Renderer`, `oh_my_test.parser.Parser`) and is implementation
detail.

### 2.1 `install()` semantics

```python
def install(
    *,
    style: str | Path | Style = "default",
    context: str = "debug",
    bridges: Iterable[str] = ("loguru", "stdlib", "print"),
    width: int | None = None,
    markdown_out: str | Path | None = None,
    capture_warnings: bool = True,
) -> InstallHandle: ...
```

Behavior contract:

| Property              | Required behavior                                                                 |
| --------------------- | --------------------------------------------------------------------------------- |
| **Idempotent**        | A second `install()` with identical args is a no-op and returns the existing Handle. |
| **Detectable**        | If `style` is unknown, raises `ValueError` with the list of known styles.        |
| **Soft-fail Bridges** | If a Bridge cannot install (e.g. loguru not importable), it is silently skipped.  Other bridges still run. |
| **Single warning**    | Total install failure (no Bridge succeeded) emits one `RuntimeWarning` and returns a no-op Handle. Never raises. |
| **Reversible**        | Calling `Handle.uninstall()` or `oh_my_test.uninstall()` restores the original sinks/handlers byte-for-byte. |

`InstallHandle` is a small dataclass:

```python
@dataclass(frozen=True)
class InstallHandle:
    style: Style
    context: str
    width: int
    active_bridges: tuple[str, ...]
    started_at: datetime

    def uninstall(self) -> None: ...
```

### 2.2 `render()` for one-shot use

```python
def render(
    payload: Any,
    *,
    style: str | Style = "default",
    context: str = "debug",
    width: int | None = None,
    out: TextIO | None = None,
) -> str | None: ...
```

If `out` is given, writes there and returns `None`. Otherwise returns the
rendered string. `payload` accepts: `str`, `dict`, `list`, `BaseException`,
`TracebackType`, or any object with `__rich_console__` (delegated to rich).

---

## 3. Module Responsibilities

### 3.1 `core.py` — Renderer + primitives (~800 lines target)

Single file containing:

- The `Renderer` class — accepts a `Theme`, `Context`, and width; exposes one
  method `render(records: list[Record]) -> str`.
- All formatting primitive functions, top-level for direct use:

```python
def badge(kind: BadgeKind, *, theme: Theme) -> str: ...
def rule(thickness: Literal["thin","thick","double"], width: int, *, theme: Theme) -> str: ...
def section(title: str, body: str, *, theme: Theme, width: int) -> str: ...
def frame(title: str, body: str, *, theme: Theme, width: int) -> str: ...
def kv_block(rows: list[tuple[str, str]], *, indent: int = 2, theme: Theme, width: int) -> str: ...
def payload_block(data: Any, *, mode: PayloadMode, theme: Theme, width: int) -> str: ...
def tracelog(tb: TracebackData, *, theme: Theme, width: int) -> str: ...
def http_failure(failure: HttpFailure, *, theme: Theme, width: int) -> str: ...
def phase_header(name: str, status: BadgeKind | None, *, theme: Theme, width: int) -> str: ...
def artifact_notice(path: Path, label: str, *, theme: Theme, width: int) -> str: ...
def critical_error_summary(records: list[Record], *, theme: Theme, width: int) -> str: ...
```

These primitives are pure functions of their inputs — no globals, no
module-level state. They are individually testable and individually
re-exportable from `oh_my_test`.

### 3.2 `parser.py` — Parser + Record types (~400 lines target)

Single file containing:

- The `Record` dataclass hierarchy (LogRecord, PayloadRecord, HttpFailure,
  Traceback, PhaseEvent, ArtifactNotice).
- The `Parser` class with `parse(raw: Any) -> Record` and per-kind
  `detect_*` methods.
- The recursive JSON-string-unwrapping routine `unwrap_nested_json(s)` —
  detects strings whose content is itself JSON and recurses. Bottoms out at
  primitives, dicts of primitives, or strings whose JSON-parse fails.
- Pattern matchers for HTTP error envelopes (NetSuite, FastAPI/Pydantic,
  Django REST framework, generic RFC-7807 problem-json).

### 3.3 `bridge.py` — Logger integrations (~300 lines target)

Three Bridge classes, each with the same shape:

```python
class Bridge(Protocol):
    name: ClassVar[str]                  # "loguru" | "stdlib" | "print"
    def can_install(self) -> bool: ...
    def install(self, sink: Sink) -> RestoreFn: ...
```

A `Sink` is a callable `(Record) -> None`. The Bridge's job is to:

1. Detect whether its target framework is in use.
2. Replace the framework's output destination with one that:
   - hands the raw line/dict/exc to `Parser.parse()`,
   - hands the resulting `Record` to the `Sink`,
3. Return a `RestoreFn` that puts the framework back exactly as it was.

`LoguruBridge` calls `loguru.logger.add(...)` with a custom format function
and stores the returned handler ID for later removal. `StdlibBridge` walks
the `logging` root logger's `.handlers` and swaps `StreamHandler` instances.
`PrintBridge` monkeypatches `sys.stdout` with a `Tee` wrapper that lets the
original stdout pass through unchanged while also feeding the parser.

### 3.4 `config.py` — TOML config + Theme/Style/Context (~250 lines target)

- `Style` and `Theme` dataclasses. A Style is the user-facing concept; a
  Theme is the resolved Token-kind → ANSI map.
- `load_config(name_or_path)` — accepts a built-in name, a path, or a Style
  object. Resolves to (Style, Theme, Context) tuple.
- Built-in style discovery: looks in `oh_my_test/configs/*.toml` packaged
  with the wheel.
- Override discovery: `~/.config/oh-my-test/style.toml`, then
  `./oh-my-test.toml`. Last write wins.
- Schema validation via `pydantic.BaseModel` (already a transitive dep via
  most environments; pinned in `pyproject.toml`).

### 3.5 `cli.py` — CLI entrypoint (~250 lines target)

Built on `click` (chosen for autocompletion + nested groups). Four
subcommands documented in §6.

---

## 4. Data Model

### 4.1 Records

```python
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

BadgeKind = Literal["ok","info","warn","error","debug","skip","retry"]
PayloadMode = Literal["full","preview","redacted"]


@dataclass(frozen=True)
class LogRecord:
    level: str                        # "INFO", "DEBUG", etc. — verbatim from source
    message: str
    timestamp: datetime
    logger_name: str | None
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PayloadRecord:
    badge: BadgeKind
    label: str                        # "post.fail", "module_run.exception", etc.
    payload: dict[str, Any]           # already JSON-unwrapped, recursively
    source: LogRecord                 # the original log line we extracted from


@dataclass(frozen=True)
class HttpFailure:
    method: str                       # "POST"
    url: str
    status: int
    title: str | None
    code: str | None                  # "USER_ERROR"
    path: str | None                  # "item.items[0]"
    detail: str
    raw: dict[str, Any]               # the full envelope
    source: LogRecord


@dataclass(frozen=True)
class TracebackData:
    exception_type: str
    exception_message: str
    frames: list["TracebackFrame"]
    cause: "TracebackData | None" = None


@dataclass(frozen=True)
class TracebackFrame:
    filename: str
    lineno: int
    function: str
    source_line: str | None
    is_user_code: bool                # see Width Resolver in ubiquitous_language.md


@dataclass(frozen=True)
class PhaseEvent:
    name: str                         # "build", "test", "teardown"
    status: BadgeKind | None          # None = "phase started", set = "phase ended"
    duration_ms: int | None


@dataclass(frozen=True)
class ArtifactNotice:
    path: Path
    label: str                        # "terminal output markdown"
```

### 4.2 Records compose into a Run

A complete render is a `list[Record]`. The Renderer walks the list once and
emits Tokens. There is no global "run" object — the list itself is the run.
This keeps tests trivially reproducible (give parser input → list of Records,
give Renderer the list → string).

---

## 5. Configuration Schema

### 5.1 `default.toml` — the data anchor

Each `configs/*.toml` follows this schema. `default.toml` is the data anchor:
when structural choices conflict (which keys exist, what type each value is,
which Token kinds the Theme exposes), this file decides. It is _not_ the
visual anchor — see §5.2.

```toml
# configs/default.toml
[meta]
name = "default"
description = "Balanced terminal output for local development"
extends = ""                          # optional: name of style to inherit from

[width]
default = 80
max = 120

[glyphs]
rule_thin = "─"
rule_thick = "━"
rule_double = "═"
frame_corner_tl = "┌"
frame_corner_tr = "┐"
frame_corner_bl = "└"
frame_corner_br = "┘"
frame_side = "│"
ellipsis = "…"

[badges]
# {kind} → (label inside brackets, color token)
ok    = { label = " ok  ", color = "green" }
info  = { label = "info ", color = "blue" }
warn  = { label = "warn ", color = "yellow" }
error = { label = "error", color = "red" }
debug = { label = "debug", color = "cyan_dim" }
skip  = { label = "skip ", color = "gray" }
retry = { label = "retry", color = "orange" }

[colors]
# {token_kind} → ANSI sequence (or rich-style token)
"frame.title"          = "bold pink"
"frame.border"         = "pink"
"section.title"        = "bold cyan"
"kv.key"               = "dim white"
"kv.value"             = "white"
"payload.brace"        = "cyan"
"payload.string"       = "yellow"
"payload.number"       = "magenta"
"tracelog.user_frame"  = "bold yellow"
"tracelog.lib_frame"   = "dim white"
"tracelog.exception"   = "bold red"

[payload]
default_mode = "full"
preview_max_string = 80
preview_max_array = 5
redaction_keys = ["password","token","secret","api_key","authorization"]

[behavior]
auto_unwrap_json_strings = true
strip_double_escapes = true            # turn \\\" into \"
detect_http_failures = true
mark_user_frames = true
```

### 5.2 `bold-debug.toml` — the visual anchor

`bold-debug` is the **screenshot-anchored style**. It exists to reproduce
the NetSuite critical-error rendering shown in [`intent.md`](intent.md) §1
— pink/magenta frame, white-on-magenta title bar, yellow status highlights,
red detail line, focus-marked tracelogs. When visual choices conflict
(palette, glyph, weight, emphasis), `bold-debug.toml` decides. It is the
acceptance target for the Phase 4 build gate (see §16).

The values below are normative for v0.1: an implementer who produces output
that disagrees with these values _and_ disagrees with the screenshot has a
bug. If output matches the screenshot but disagrees with these values, the
TOML is wrong and gets updated.

```toml
# configs/bold-debug.toml
# Visual anchor — matches the NetSuite critical-error screenshot in
# intent.md §1. Inherits structure from default.toml; overrides palette,
# emphasis rules, and glyphs.

[meta]
name = "bold-debug"
description = "NetSuite-style debug aesthetic — pink critical panels, yellow status highlights, red detail."
extends = "default"
schema_version = 1

[width]
default = 100
max = 140

[glyphs]
rule_thin = "─"
rule_thick = "━"
rule_double = "═"
frame_corner_tl = "╭"
frame_corner_tr = "╮"
frame_corner_bl = "╰"
frame_corner_br = "╯"
frame_side = "│"
ellipsis = "…"
focus_marker = "▸"                    # leading glyph on the user-code Tracelog frame

[badges]
ok    = { label = " ok  ", color = "bold green" }
info  = { label = "info ", color = "bold blue" }
warn  = { label = "warn ", color = "bold yellow" }
error = { label = "error", color = "bold white on red" }
debug = { label = "debug", color = "bold cyan" }
skip  = { label = "skip ", color = "dim white" }
retry = { label = "retry", color = "bold orange3" }

[colors]
# Critical-error frame — the load-bearing visual. The title bar is white
# text on a magenta background; the rules above and below it are solid
# magenta of the same hue.
"frame.title"          = "bold white on bright_magenta"
"frame.title_pad"      = "white on bright_magenta"
"frame.border"         = "bright_magenta"
"frame.rule"           = "bright_magenta"

# Sub-section labels inside the frame ("exception", "failure #1") match
# the frame border hue but without the bar treatment.
"section.title"        = "bold bright_magenta"
"section.label"        = "bright_magenta"

# KV blocks: dim keys, white values, with an emphasis variant for highlighted
# fields like HTTP status codes and error codes.
"kv.key"               = "dim white"
"kv.value"             = "white"
"kv.value_emphasis"    = "bold yellow on grey15"

# Payload blocks render JSON with cyan keys, yellow strings, magenta numbers.
"payload.brace"        = "bright_cyan"
"payload.key"          = "bright_cyan"
"payload.string"       = "yellow"
"payload.number"       = "magenta"
"payload.null"         = "dim white"
"payload.bool"         = "bold magenta"

# Tracelog: user-code frame in bold yellow, library frames dimmed,
# exception type/message in bold red.
"tracelog.user_frame"  = "bold yellow"
"tracelog.lib_frame"   = "dim white"
"tracelog.exception"   = "bold red"
"tracelog.source_line" = "white"
"tracelog.focus_arrow" = "bold yellow"

# HTTP failure summaries: 4xx is yellow-on-grey, 5xx is red-on-grey,
# detail message is bright red, code is bold yellow.
"http.method"          = "bold cyan"
"http.url"             = "underline white"
"http.status_2xx"      = "bold green"
"http.status_3xx"      = "bold cyan"
"http.status_4xx"      = "bold yellow on grey15"
"http.status_5xx"      = "bold white on red"
"http.title"           = "bold yellow"
"http.code"            = "bold yellow"
"http.path"            = "white"
"http.detail"          = "bright_red"

# Artifact notices ("terminal output markdown: /opt/...") get a dim cyan
# label and an underlined cyan path.
"artifact.label"       = "dim cyan"
"artifact.path"        = "underline cyan"

[payload]
default_mode = "full"
preview_max_string = 120
preview_max_array = 8
redaction_keys = ["password","token","secret","api_key","authorization","cookie","set-cookie"]

[behavior]
auto_unwrap_json_strings = true
strip_double_escapes = true
detect_http_failures = true
mark_user_frames = true

# bold-debug-specific behaviors:
emphasize_status_codes = true             # any status >= status_highlight_cutoff renders in kv.value_emphasis
status_highlight_cutoff = 400
critical_error_summary_glyphs = "thick"   # CRITICAL ERROR SUMMARY frame uses rule_thick top/bottom
title_bar_padding = 1                     # spaces of magenta padding around the frame title text
focus_marker_user_frame = true            # prepend glyphs.focus_marker to the user-code Tracelog frame
```

The `extends = "default"` line means an implementer only writes the deltas
from `default.toml`. The `[colors]` table above is the full visual surface
of the package — every Token kind referenced anywhere in `core.py` must
appear in at least one config.

### 5.3 Style resolution order

When `install(style=X)` runs:

1. If `X` is a `Style` object, use it directly.
2. Else if `X` matches a built-in name, load `configs/{X}.toml` from the
   wheel.
3. Else if `X` is a `Path`, load that file.
4. Apply `[meta].extends` recursively (bounded depth = 4) so users can write
   thin overrides.
5. Apply user-overrides from `~/.config/oh-my-test/style.toml` if present.
6. Apply project-overrides from `./oh-my-test.toml` if present.

This ordering means: user repo → user home → built-in. The repo wins.

---

## 6. CLI Surface

```
$ oh-my-test --help
Usage: oh-my-test [OPTIONS] COMMAND [ARGS]...

  Opinionated terminal formatting for tests, debugging, and agents.

Options:
  --style TEXT             default | bold-debug | ci | agent | <path>
  --context TEXT           debug | test | ci | agent | smoke
  --width INTEGER          Force terminal width (default: auto)
  --no-color               Strip all ANSI sequences
  --payload TEXT           full | preview | redacted
  --markdown-out PATH      Write a Markdown sidecar to this path
  --config PATH            Override config file
  --version
  --help

Commands:
  demo     Render a fixture gallery exercising every primitive.
  render   Render a single input (file, stdin, or arg).
  wrap     Run a child command and render its output as it streams.
  doctor   Report environment capability and current configuration.
```

### 6.1 `demo`

```
oh-my-test demo
oh-my-test demo --style bold-debug
oh-my-test demo --style ci --markdown-out demo.md
```

Renders one of every primitive — every badge, every rule thickness, a
Section, a Frame, a KV Block, a Payload Block in all three modes, a
Tracelog, an HttpFailure summary, a PhaseEvent line, an ArtifactNotice. Used
for snapshot tests and screenshot-grade demos.

### 6.2 `render`

```
oh-my-test render --input examples/netsuite_failure.json
oh-my-test render --format markdown < log.json
oh-my-test render "Traceback (most recent call last)..."
```

Pipes / files / arg-strings all valid. `--format` selects the OUTPUT format:
`terminal` (default), `markdown`, `plain`, or `json` (re-emits the parsed
Records as JSON, useful for piping to other agents).

### 6.3 `wrap`

```
oh-my-test wrap -- pytest tests/
oh-my-test wrap --style ci -- python script.py
```

Runs the subcommand. Captures stdout/stderr line by line; each line goes
through `Parser.parse()`. Phase markers (`==== begin: <name> ====` /
`==== end: <name> [<status>] ====`) are detected. On exit, prints a
`CRITICAL ERROR SUMMARY` Frame if any `[ error ]` records or non-zero exit
code occurred.

Exit code: 0 if the wrapped command exits 0 _and_ no `[ error ]` records
seen; 1 otherwise.

### 6.4 `doctor`

```
oh-my-test doctor
```

Reports:

- Python version
- Terminal: `isatty`, detected width, `COLORTERM`, `TERM`
- Color support: NO_COLOR env var, ANSI 24-bit support
- Config discovery: paths checked, paths found, active style
- Bridge availability: loguru importable? logging configured? print capture available?
- Install state: is `oh_my_test.install()` currently active?

Format: same KV Block primitives as the rest of the package eats its own dog
food.

---

## 7. Loguru Integration in Detail

This is the load-bearing integration. Document it in full so an implementer
can reproduce it without reading loguru's source.

### 7.1 Why a sink and not a handler

Loguru exposes `logger.add(sink, ...)` where `sink` can be a callable. Adding
an `oh-my-test` sink does not displace existing sinks — both fire. To produce
"drag and drop" behavior, we _do_ want to displace loguru's default
stderr sink because otherwise the user sees both raw and pretty output.

The procedure:

1. Snapshot loguru's current sink IDs via `logger._core.handlers` (private,
   but stable across loguru 0.5+).
2. For each existing sink whose target is `sys.stderr` or `sys.stdout`, call
   `logger.remove(handler_id)` and remember `(handler_id, original_config)`.
3. Add the `oh-my-test` sink.
4. On `uninstall()`, remove our sink and re-add the originals with their
   original configs.

We do _not_ touch sinks pointing at files, sockets, or third-party
collectors. Those keep firing untouched. This is critical for not breaking
production telemetry.

### 7.2 The sink callable

```python
def _loguru_sink(message: "loguru.Message") -> None:
    record = message.record
    log_record = LogRecord(
        level=record["level"].name,
        message=record["message"],
        timestamp=record["time"],
        logger_name=record["name"],
        extra=dict(record["extra"]),
    )
    parsed = parser.parse(log_record)
    rendered = renderer.render([parsed])
    print(rendered, file=sys.stderr)
```

Signature is dictated by loguru: a callable taking a `Message`.

### 7.3 Override of INFO-level specifically

The user requirement is that **info level is overloaded in particular**.
Concretely: the parser should look harder at INFO messages because that is
where non-error-but-still-noisy logs accumulate (NetSuite request payloads,
debug snapshots, etc.). Implementation:

```python
def parse(self, log_record: LogRecord) -> Record:
    if log_record.level == "INFO" and self._looks_like_payload(log_record.message):
        return self._parse_payload(log_record)  # PayloadRecord
    if self._looks_like_traceback(log_record.message):
        return self._parse_traceback(log_record)
    if self._looks_like_http_envelope(log_record.message):
        return self._parse_http_failure(log_record)
    return log_record   # fall-through: render as plain LogRecord
```

The level check is the first switch because INFO is the most common case
and we want the early-return to be cheap.

---

## 8. Stdlib `logging` Integration

### 8.1 Handler swap, not filter

A filter is per-logger and additive; a handler swap is global and
substitutive. Substitutive matches the drag-and-drop contract.

Procedure:

1. Find all `logging.StreamHandler` instances on the root logger.
2. For each, record `(handler, handler.stream, handler.formatter, handler.level)`.
3. Replace with an `OhMyTestHandler` instance that owns the same stream and
   level but whose `emit()` routes through Parser → Sink.
4. On `uninstall()`, restore the original handlers.

Loggers below root that have explicit handlers attached are left alone —
those are typically library-specific configurations that the package author
wants intact.

### 8.2 The handler

```python
class OhMyTestHandler(logging.Handler):
    def __init__(self, sink: Callable[[Record], None], parser: Parser, level: int = logging.NOTSET):
        super().__init__(level)
        self._sink = sink
        self._parser = parser

    def emit(self, record: logging.LogRecord) -> None:
        try:
            log_record = LogRecord(
                level=record.levelname,
                message=record.getMessage(),
                timestamp=datetime.fromtimestamp(record.created),
                logger_name=record.name,
                extra=dict(getattr(record, "extra", {}) or {}),
            )
            parsed = self._parser.parse(log_record)
            self._sink(parsed)
        except Exception:                # pragma: no cover — last-resort
            self.handleError(record)
```

The bare `except` is required by `logging.Handler` convention. We delegate
to `Handler.handleError()`, which respects `logging.raiseExceptions`.

---

## 9. JSON Payload Unwrapping

This is the highest-leverage transformation. Worked example:

**Input** (`logger.info(...)` call site):

```python
logger.info(json.dumps({
    "error": json.dumps({
        "type": "https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.1",
        "title": "Bad Request",
        "status": 400,
        "o:errorDetails": [{
            "detail": "Error while accessing a resource. You have entered an Invalid Field Value 682 for the following field: item.",
            "o:errorPath": "item.items[0]",
            "o:errorCode": "USER_ERROR",
        }],
    }),
    "object_name": "service_invoice",
    "reason": "post_failed",
}))
```

The string that arrives at the sink:

```
{"error": "{\"type\":\"https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.1\",\"title\":\"Bad Request\",\"status\":400,\"o:errorDetails\":[{\"detail\":\"Error while accessing a resource. You have entered an Invalid Field Value 682 for the following field: item.\",\"o:errorPath\":\"item.items[0]\",\"o:errorCode\":\"USER_ERROR\"}]}", "object_name": "service_invoice", "reason": "post_failed"}
```

### 9.1 Unwrap algorithm

```python
def unwrap_nested_json(value: Any, max_depth: int = 6) -> Any:
    if max_depth <= 0:
        return value
    if isinstance(value, str):
        s = value.strip()
        if s.startswith(("{", "[")) and s.endswith(("}", "]")):
            try:
                inner = json.loads(s)
                return unwrap_nested_json(inner, max_depth - 1)
            except json.JSONDecodeError:
                return value
        return value
    if isinstance(value, dict):
        return {k: unwrap_nested_json(v, max_depth - 1) for k, v in value.items()}
    if isinstance(value, list):
        return [unwrap_nested_json(v, max_depth - 1) for v in value]
    return value
```

Bounded depth (`max_depth=6`) prevents pathological inputs from causing
unbounded recursion. The default is conservative; the actual NetSuite case
needs depth 2.

### 9.2 HTTP envelope detection

After unwrapping, we check whether the dict matches a known HTTP-error shape:

```python
HTTP_ENVELOPE_SIGNATURES = [
    # NetSuite / RFC-7807
    {"required_keys": {"type", "title", "status"}, "kind": "rfc7807"},
    # FastAPI / Starlette default
    {"required_keys": {"detail"}, "kind": "starlette"},
    # Django REST Framework
    {"required_keys": {"detail", "status_code"}, "kind": "drf"},
    # Generic NetSuite o:errorDetails
    {"required_keys": {"o:errorDetails"}, "kind": "netsuite", "any_keys": True},
]
```

If a signature matches, we extract canonical fields (`method`, `url`,
`status`, `title`, `code`, `path`, `detail`) and produce an `HttpFailure`
record. URL and method come from sibling keys in the original log dict
(`object_name`, `reason`, `url`) when available; otherwise they are `None`
and the rendering omits those rows.

---

## 10. Traceback Formatting

### 10.1 Sources

A Traceback can arrive as:

- A captured stderr block matching the pattern `^Traceback \(most recent call last\):`.
- A `BaseException` instance passed to `oh_my_test.render(exc)`.
- A `loguru` record with `record["exception"]` populated (loguru's
  `logger.opt(exception=True).info(...)` pattern).
- A `logging.LogRecord` with `exc_info` set.

### 10.2 Rendering

The Tracelog primitive:

1. Renders a thick top rule.
2. Renders the exception type + message in `tracelog.exception` color.
3. Iterates frames bottom-up. The deepest frame whose `filename` does not
   start with any of `site_packages_roots()` is the **focus frame** and
   receives the user-frame color.
4. Each frame: aligned `filename:lineno  in <function>` row + indented
   source line (if available).
5. If `cause` is set, recursively renders the cause Tracelog with a
   `Caused by:` separator.

This deviates from rich.traceback in one way: we mark exactly one user
frame per Tracelog, not all of them. Single highlight = single anchor for
the eye / agent.

### 10.3 `site_packages_roots()`

```python
def site_packages_roots() -> tuple[str, ...]:
    return tuple(p for p in sys.path if "site-packages" in p) + (
        sys.prefix + "/lib",
        sys.base_prefix + "/lib",
    )
```

Configurable via `[behavior].user_code_roots` in TOML for monorepo cases
where user code lives outside the cwd.

---

## 11. Width and Color Resolution

### 11.1 Width

Order:

1. `--width` CLI flag.
2. `OH_MY_TEST_WIDTH` env var.
3. `oh_my_test.install(width=...)` keyword.
4. `shutil.get_terminal_size((80, 24)).columns`.
5. 80.

Width is locked at install time. Re-resolving every line is wasteful and
makes snapshots brittle.

### 11.2 Color

Order:

1. `--no-color` CLI flag → no ANSI.
2. `NO_COLOR` env var (any non-empty value) → no ANSI. (Per
   <https://no-color.org>.)
3. `OH_MY_TEST_FORCE_COLOR=1` → force ANSI even on non-TTY.
4. `sys.stderr.isatty()` → ANSI if true, no ANSI otherwise.

This means `oh-my-test` produces clean output when redirected to a file
without any user intervention.

---

## 12. Markdown Sidecar

When `markdown_out=PATH` is set, every Record is _also_ emitted to that path
as Markdown. The Markdown rendering is a separate code path in
`core.py`, named `render_markdown(records: list[Record]) -> str`.

Mapping:

| Terminal primitive | Markdown form                                 |
| ------------------ | --------------------------------------------- |
| Frame              | `## TITLE` followed by horizontal rule        |
| Section            | `### TITLE`                                   |
| Badge              | `**[ kind ]**` (bolded)                       |
| Rule (thick)       | `---`                                         |
| KV Block           | Bullet list of `- **key**: value`             |
| Payload Block      | Fenced code block, language `json`            |
| Tracelog           | Fenced code block, language `python-traceback`|
| HttpFailure        | Definition-list style (`**Field**\n: value`)  |
| ArtifactNotice     | Markdown link `[label](path)`                 |

Markdown output is _additive_, not a replacement for terminal output. Both
are produced when both are requested.

---

## 13. Testing Strategy

### 13.1 Three layers of tests

| Layer            | What it verifies                                 | Speed     |
| ---------------- | ------------------------------------------------ | --------- |
| Primitive units  | Each `core.py` primitive renders correctly       | <1ms each |
| Parser units     | Each `parse_*` correctly classifies its input    | <1ms each |
| Snapshot tests   | Whole-record-list rendered to ASCII matches      | <50ms each|
| CLI integration  | `oh-my-test demo`, `render`, `wrap` end-to-end   | <1s each  |
| Bridge tests     | Loguru and stdlib install/uninstall round-trip   | <100ms each|

### 13.2 Snapshot tests

Stored in `tests/snapshots/{style}/{fixture}.txt` with ANSI stripped. Regenerate
via `pytest --snapshot-update`. CI runs without `--snapshot-update` and fails
on drift.

### 13.3 Bridge install/uninstall round-trip

The hard requirement from `intent.md` §4.4. For each Bridge:

```python
def test_loguru_install_uninstall_roundtrip():
    before = snapshot_loguru_state()
    handle = oh_my_test.install(bridges=("loguru",))
    assert snapshot_loguru_state() != before
    handle.uninstall()
    assert snapshot_loguru_state() == before
```

`snapshot_loguru_state()` serializes `loguru.logger._core.handlers` to a
comparable structure.

### 13.4 Determinism rules

- All snapshots are generated with `--no-color`.
- Timestamps inside Records are normalized to a fixed value
  (`datetime(2026, 1, 1, 0, 0, 0)`) by a conftest fixture.
- Width is forced to 80 columns.

### 13.5 The bold-debug screenshot-parity test

One test stands apart from the others: the Phase 4 visual acceptance gate
(see §16). Unlike snapshot tests it is _not_ ANSI-stripped — it captures the
full ANSI byte stream of `bold-debug` rendering the NetSuite fixture, and
compares against a checked-in reference. The reference is committed under
`tests/snapshots/bold-debug/netsuite_failure.ansi`, alongside a rendered PNG
(`netsuite_failure.png`) used for human visual review.

This test fails on any palette drift, glyph swap, or emphasis change. That
is intentional — `bold-debug` is the project's visual contract and changes
to it are reviewed manually before the snapshot is regenerated.

---

## 14. Packaging and Install

### 14.1 `pyproject.toml` skeleton

```toml
[build-system]
requires = ["setuptools>=61.0"]
build-backend = "setuptools.build_meta"

[project]
name = "oh-my-test"
version = "0.1.0"
description = "Opinionated terminal formatter for tests, debugging, and agents."
readme = "README.md"
requires-python = ">=3.12"
authors = [{ name = "Johnson" }]
license = { text = "MIT" }
dependencies = [
    "rich>=13,<15",       # color rendering, fallback markup
    "click>=8,<9",        # CLI
    "tomli>=2,<3 ; python_version<'3.11'",
    "pydantic>=2,<3",     # config schema validation
]

[project.optional-dependencies]
loguru = ["loguru>=0.7,<1"]
dev = ["pytest>=8,<10", "pytest-snapshot>=0.9,<1", "ruff>=0.5,<1"]

[project.scripts]
oh-my-test = "oh_my_test.cli:main"

[tool.setuptools.package-data]
oh_my_test = ["configs/*.toml"]

[tool.setuptools.packages.find]
where = ["src"]
```

### 14.2 Install commands (matches the existing summary)

```bash
# One-shot tool install
uv tool install /Users/dev/ai-gen-tooling/oh-my-test --python 3.12 --reinstall

# Editable dev install
cd /Users/dev/ai-gen-tooling/oh-my-test
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[loguru,dev]'
```

### 14.3 Optional shell helper

`scripts/oh-my-test.sh` provides shorthand wrappers:

```bash
omt-test()  { oh-my-test wrap --style bold-debug -- "$@"; }
omt-ci()    { oh-my-test wrap --style ci --markdown-out "ci-$(date +%s).md" -- "$@"; }
omt-agent() { oh-my-test wrap --style agent -- "$@"; }
```

Sourcing this file is optional. The package is fully usable without it.

---

## 15. Versioning and Compatibility

- v0.1: locked public API surface (the six functions in §2).
- v0.2 may add primitives but cannot remove or rename them.
- Style TOML schema is versioned via `[meta].schema_version = 1`. A future
  schema bump would add `=2` and back-compat-load the v1 form.

Loguru is an optional dependency. The loguru integration is wrapped in
`try: import loguru`; absence of loguru disables `LoguruBridge` and emits no
warning (it is the most common case for `logging`-only users).

---

## 16. Build Plan

The implementation proceeds in nine phases. Phase 4 — **bold-debug visual
parity** — is the load-bearing acceptance gate. Nothing in Phases 5–8
merges until Phase 4 visually reproduces the screenshot referenced in
[`intent.md`](intent.md) §1 using `configs/bold-debug.toml` from §5.2.

`bold-debug` is the design anchor; `default` is the data anchor. When
visual choices conflict, `bold-debug.toml` decides; when structural choices
conflict, `default.toml` decides. The `intent.md` screenshot is normative
for Phase 4 — if the TOML produces output that disagrees with it, the TOML
is wrong, not the screenshot.

### Phase 0 — Skeleton
- Create the layout from §1.
- Stub each module from §3 (empty bodies, public symbols only).
- `pyproject.toml` from §14.1.

**Exit gate:** `pip install -e .` succeeds; `oh-my-test --version` prints.

### Phase 1 — Theming foundation
- `config.py`: Style/Theme dataclasses, TOML loader, override resolution
  per §5.3.
- `configs/default.toml` from §5.1 — the data anchor.
- **`configs/bold-debug.toml` from §5.2 — the visual anchor.** This is
  written in Phase 1 (not deferred) so Phases 2–4 have the visual target
  in hand.
- Token-kind catalog locked: every Token kind referenced anywhere in
  `core.py` must already exist in both TOML files.

**Exit gate:** `oh-my-test doctor --style bold-debug` loads cleanly and
reports every Token kind from §3.1 as resolved against the Theme.

### Phase 2 — Parser
- `parser.py`: Record dataclasses, `Parser.parse()`, `unwrap_nested_json()`,
  HTTP envelope detection per §9.
- `examples/netsuite_failure.json` checked in — the fixture matching the
  screenshot.
- Golden parse output at `tests/snapshots/parser/netsuite_failure.json`.

**Exit gate:** parsing the NetSuite fixture produces the exact Record list
in the golden — `HttpFailure` with `status=400`, `code="USER_ERROR"`,
`path="item.items[0]"`, `detail="Error while accessing a resource…"`, plus
the surrounding `Traceback` with the user frame correctly identified.

### Phase 3 — Primitives in plain text
- `core.py`: every primitive from §3.1, rendered through the **`ci` style
  only** (no ANSI). This validates structure without spending review time
  on color.
- ANSI-stripped snapshot tests for each primitive.

**Exit gate:** all primitives match their `ci` snapshots deterministically
(width=80, fixed timestamp).

### Phase 4 — bold-debug visual parity ← **load-bearing milestone**
This phase is the project's visual contract. It exists to make every later
phase a delta against a known-good reference.

Implementation work:
- Wire the `bold-debug` Theme through the Renderer.
- Implement the title-bar treatment for Frame: `frame.title_pad` padding +
  `frame.title` text + `frame.title_pad` padding, all on the magenta
  background, with magenta rules above and below.
- Implement HTTP-status emphasis: any status `>= status_highlight_cutoff`
  is rendered with `kv.value_emphasis` (yellow-on-grey15).
- Implement focus-frame highlighting: the deepest user-code Tracelog frame
  is prepended with `glyphs.focus_marker` and rendered in
  `tracelog.user_frame`; library frames render in `tracelog.lib_frame`.
- Implement detail-line color: `http.detail` rendered in `bright_red`.
- Implement section labels: `exception`, `failure #1` etc. rendered in
  `section.label` (matching the frame border hue without the bar).

**Exit gate (the project's anchor test):**
```
oh-my-test render --input examples/netsuite_failure.json --style bold-debug
```
…produces a `CRITICAL ERROR SUMMARY` Frame whose magenta rules, white-on-
magenta title bar, yellow status highlight on `400`, red detail line, and
focus-marked Tracelog visually match the reference screenshot in
`intent.md` §1.

Two artifacts are committed at this gate:

- `tests/snapshots/bold-debug/netsuite_failure.ansi` — the raw ANSI byte
  stream (per §13.5).
- `tests/snapshots/bold-debug/netsuite_failure.png` — a rendered terminal
  screenshot for human side-by-side review against the original.

Johnson reviews the PNG before Phase 4 merges. If the PNG disagrees with
the screenshot, Phase 4 does not pass and Phases 5–8 do not begin.

### Phase 5 — Bridges
- `LoguruBridge`, `StdlibBridge`, `PrintBridge` per §3.3, §7, §8.
- Install/uninstall round-trip tests per §13.3.

**Exit gate:** snapshot-equal logger state pre-install and post-uninstall
for all three bridges. End-to-end test: a script that imports `loguru`,
calls `oh_my_test.install(style="bold-debug")`, and emits an `INFO` log of
the NetSuite payload renders byte-for-byte identical to the Phase 4 anchor
ANSI snapshot.

### Phase 6 — CLI
- `demo`, `render`, `wrap`, `doctor` per §6.
- `wrap` exit-code semantics from §6.3.

**Exit gate:** `oh-my-test demo --style bold-debug` renders the full
fixture gallery; `oh-my-test wrap -- pytest tests/` runs the package's
own test suite through itself without breaking pytest's own output.

### Phase 7 — Markdown sidecar
- `render_markdown()` per §12.
- `--markdown-out` flag wired through every subcommand.

**Exit gate:** Markdown sidecar of the Phase 4 anchor input renders cleanly
in a Markdown previewer with all Frames/Sections/KV Blocks/Tracelogs
recognizable as their terminal counterparts.

### Phase 8 — `ci` and `agent` styles
- `configs/ci.toml`, `configs/agent.toml`.
- Snapshot tests for the same fixtures across all four styles.

**Exit gate:** the four-style snapshot grid (default × bold-debug × ci ×
agent, applied to each fixture in `examples/`) is fully populated and
green under `pytest`.

### Cross-cutting build rules
1. **No phase ships without its exit gate green.** Phase order is strict;
   no Phase 5 work begins before Phase 4 visual review passes.
2. **bold-debug is the design anchor, default is the data anchor** —
   restated for emphasis. This is the single most-cited rule during code
   review.
3. **The screenshot in `intent.md` is normative for Phase 4.** It is the
   acceptance target. If `bold-debug.toml` produces output that disagrees
   with the screenshot, the TOML is updated, not the test.
4. **Token kinds are append-only.** Once a kind is defined in any config,
   it cannot be renamed without a major-version bump. New kinds may be
   added in any phase.
5. **No Bridge work before Phase 5.** It is tempting to wire up loguru
   early because "drag-and-drop" is the headline feature. Resist it. The
   visual contract has to be locked first or Bridges integrate against
   moving targets.

---

## 17. Out of Scope (Do Not Build for v0.1)

Restated from `intent.md` §6 and §7 for spec-level clarity. Do not implement:

- A custom-renderer plugin system.
- Async sinks. Loguru's async sink is supported by virtue of being a sink;
  `oh-my-test` itself does not expose async APIs.
- Live-update / TUI dashboards.
- Remote shipping / OTLP / Sentry / Datadog integrations.
- Per-call-site decorators (`@oh_my_test.format`).
- Localization beyond English label text.
- Windows Console API beyond what `colorama` provides automatically.
- Non-Python source loggers (Go/JS bridge).

Each of these is an `intent.md`-anchored "no". A reviewer who sees one of
these in a PR reverts it on sight.

---

## 18. Open Questions

These are deliberately left unresolved for the implementation phase:

1. **Should `wrap` re-emit the child's stdout untouched in `--passthrough`
   mode?** Useful when the user wants `oh-my-test` to be inert when piping
   to another tool. Currently undecided. Likely yes, gated behind a flag.

2. **Should the parser remember "I saw this same payload 3 times in 100ms"
   and collapse repeats?** Real NetSuite logs are often duplicated. Could
   live in v0.2 as a `[behavior].dedupe_window_ms` config knob.

3. **Does `install()` accept `style="auto"` to pick `bold-debug` on TTY and
   `ci` on non-TTY?** Probably yes. Defer to first-pass implementation.

4. **Should `agent` style emit a leading `<!-- oh-my-test:v0.1 -->` HTML
   comment so downstream agents can detect framing?** Maybe. Cheap to add,
   reversible. Defer.

These do not block the spec.

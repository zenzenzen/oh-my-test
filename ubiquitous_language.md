# ubiquitous_language.md — `oh-my-test`

> Shared vocabulary for `oh-my-test`. Every term here has exactly one meaning
> in the codebase, the configs, the CLI, and the documentation. If a concept
> needs a new word, add it here _first_, then to the code.

This file is the source of truth for naming. If a function name in `core.py`
disagrees with this file, the file wins and the code gets renamed.

---

## A. Core Concepts

### Record
A single thing that arrives at the formatter and must be rendered. Always one
of these subtypes — never overlapping:

| Record type        | Source                                                 | Example                                              |
| ------------------ | ------------------------------------------------------ | ---------------------------------------------------- |
| **LogRecord**      | `logger.info(...)`, `logger.debug(...)`, `print()`     | `[debug] post.fail: {...}`                           |
| **PayloadRecord**  | A LogRecord whose message body is JSON-shaped          | `{"error": "...", "object_name": "service_invoice"}` |
| **HttpFailure**    | A PayloadRecord matching an HTTP-error envelope        | NetSuite `o:errorDetails` payload                    |
| **Traceback**      | A Python traceback captured from stderr or `exc_info`  | `Traceback (most recent call last)…`                 |
| **PhaseEvent**     | An emitted "we are entering phase X" marker            | `prep`, `build`, `test`, `teardown`                  |
| **ArtifactNotice** | A side-channel pointer to a file written during a run  | `terminal output markdown: /opt/.../output.md`       |

The parser's only job is to classify input into exactly one Record type. The
formatter's only job is to render Records.

### Frame
A bordered visual region in the terminal output. Has a top rule, a bottom
rule, an optional title bar, and arbitrary content between.

Frames are the largest visual primitive. A `CRITICAL ERROR SUMMARY` block is
one Frame. A `BUILD PHASE` section header is _not_ a Frame — it is a Section.

### Section
A titled but unbordered region. Lighter than a Frame, used for phase
delineation when an error has not occurred. Visually: heading text + thin rule.

### Badge
A short bracketed status token attached to the start of a line. Always one of
the seven canonical badges (see §C). Badges are color-coded by **kind**, not by
the line content. `[ ok ]` is always the same green regardless of what
follows.

### Rule
A horizontal divider made of repeating glyphs. Three thicknesses:

- **Thin rule** — `─────────` (single line, U+2500). Used inside Sections.
- **Thick rule** — `━━━━━━━━━` (heavy line, U+2501). Used as Frame top/bottom.
- **Double rule** — `═════════` (U+2550). Used only at run boundaries.

The rule glyphs are config-controlled tokens; the _semantic_ thickness is
fixed.

### Block
A contiguous chunk of rendered output that is logically atomic. Examples:
key-value Block, payload Block, traceback Block. Blocks compose into Frames
and Sections.

### KV Block
A Block of aligned `key : value` rows. The colon column is the **K-column**
and is computed once per KV Block based on the longest key. Indentation
inside a KV Block is two spaces from the enclosing Frame's left edge.

### Payload Block
A Block that renders a Python `dict` / `list` / unwrapped JSON. Has three
display modes (selectable per-call or via `--payload`):

| Mode       | Behavior                                                       |
| ---------- | -------------------------------------------------------------- |
| `full`     | Render every key, every value, every nested level              |
| `preview`  | Truncate strings >80 chars, collapse arrays >5 items           |
| `redacted` | Replace values matched by `redaction_keys` with `«redacted»`   |

### Tracelog
The internal name for `oh-my-test`'s rendered traceback. A Tracelog is a
Block that has been rewritten from a raw Python traceback into:

- aligned file/line/function header rows
- a **focus marker** on the deepest user-code frame (the first frame whose
  path does not start with a `site-packages_roots` prefix)
- syntax-colored source lines
- the final exception type and message rendered as a sub-Frame

The focus marker is what makes a Tracelog scannable. Without it, agents
re-read the whole traceback to find the user-code frame.

---

## B. Style and Context

### Style
A named visual preset, defined by a TOML config in `configs/`. Determines
glyph choices, color palette, badge spacing, and Frame thickness.

Built-in styles:

| Style name   | Audience          | ANSI? | Glyphs    | Notes                                  |
| ------------ | ----------------- | ----- | --------- | -------------------------------------- |
| `default`    | local dev TTY     | yes   | unicode   | Balanced, readable                     |
| `bold-debug` | NetSuite-style    | yes   | unicode   | Pink critical panels, cyan payloads    |
| `ci`         | non-TTY pipelines | no    | ascii     | Stable diff-friendly output            |
| `agent`      | LLM consumers     | no    | ascii     | Structural delimiters, no decoration   |

A user-supplied TOML at `~/.config/oh-my-test/style.toml` overrides any
built-in style of the same name.

### Context
A named _intent_, distinct from Style. Determines _what_ gets emitted, not
_how_ it looks. Built-in contexts:

- `debug` — verbose; full payloads, all phases.
- `test` — pytest-friendly; phases collapsed unless they fail.
- `ci` — same content as `test` but emits Markdown sidecar artifacts.
- `agent` — full payloads, structural delimiters, no color.
- `smoke` — only Frames for failures; everything else suppressed.

A run is always `(Style, Context)`. The four built-in styles correspond by
default to the four built-in contexts of the same name, but they can be
mixed: `--context debug --style ci` is valid and means "verbose content,
plain text rendering".

---

## C. The Seven Badges

These are the only badges that exist. New status concepts must reuse one of
the seven, not introduce a new badge.

| Badge       | Color (default style) | Meaning                                      |
| ----------- | --------------------- | -------------------------------------------- |
| `[ ok ]`    | green                 | Step passed / assertion held                 |
| `[ info ]`  | blue                  | Informational, no judgment                   |
| `[ warn ]`  | yellow                | Soft failure, run continues                  |
| `[ error ]` | red                   | Hard failure, may abort run                  |
| `[ debug ]` | dim cyan              | Diagnostic emission, low priority            |
| `[ skip ]`  | dim gray              | Step intentionally not run                   |
| `[ retry ]` | orange                | Operation about to be reattempted            |

Badge text is fixed at **5 chars between brackets**, padded with spaces. This
is what gives the output its column-aligned look without any per-line
calculation.

---

## D. Integration Surface

### Install
The runtime act of `oh-my-test` taking over an existing logging stack. Always
performed by `oh_my_test.install(...)`. Never partial — installation either
succeeds completely (all detected loggers swapped) or rolls back to the
pre-call state and emits a single stderr warning.

### Bridge
A module that adapts `oh-my-test`'s formatter to a specific logging library.
Three Bridges ship in v0.1:

- `LoguruBridge` — replaces loguru's default sink with an `oh-my-test` sink.
- `StdlibBridge` — replaces `logging.StreamHandler` instances with an
  `oh-my-test` handler.
- `PrintBridge` — wraps `sys.stdout` so plain `print()` calls flow through
  the parser.

`install()` activates whichever Bridges apply. A user can opt out per-Bridge:
`oh_my_test.install(bridges=("loguru",))`.

### Sink
The loguru-specific term for a destination. `oh-my-test`'s loguru integration
is implemented as a sink callable — this is the loguru-native extension point
and is the _only_ way `LoguruBridge` interacts with loguru.

### Handler
The stdlib-`logging`-specific term for a destination. `StdlibBridge` registers
a `logging.Handler` subclass, never a logger filter.

### Capture
The act of redirecting an output stream into the parser. `PrintBridge` does
capture on `sys.stdout`. `wrap` (the CLI subcommand) does capture on a
subprocess's `stdout` and `stderr`.

---

## E. CLI Vocabulary

### Subcommand
A first-positional argument to the `oh-my-test` CLI. The four subcommands:

- `demo`   — render a fixture gallery showing every primitive
- `render` — read a JSON or text input, classify it, render it, exit
- `wrap`   — execute a child command and render its output as it streams
- `doctor` — report environment capability and current configuration

### Flag
A second-class CLI argument: `--style`, `--context`, `--width`, `--no-color`,
`--payload`, `--markdown-out`, `--config`. Flags apply to all subcommands
except where noted in `SPEC.md`.

### Markdown Sidecar
A separate `.md` file written alongside terminal output, containing the same
content rendered as Markdown. Enabled by `--markdown-out PATH` or
`context = "ci"`. Distinct from the terminal output — never a substitute.

---

## F. Internal Architecture Vocabulary

### Token
The smallest unit the styles system understands. A Token is a (kind, text)
pair: `("badge.error", "[ error ]")`, `("rule.thick", "━" * 78)`. Tokens are
rendered to ANSI by `styles.py`'s `render_token()`.

### Theme
The active mapping from Token kinds to ANSI escape sequences. One Theme per
Style. Themes are loaded from TOML at startup.

### Renderer
The object that turns a list of Records into a list of Tokens. There is
exactly one Renderer class — `oh_my_test.core.Renderer`. It does not
subclass; configuration drives behavior.

### Parser
The object that turns raw input (string, dict, exception, traceback object)
into Records. Exactly one class — `oh_my_test.parser.Parser`. Detection
methods are named `detect_<kind>()` and return `None` or a Record.

### Width Resolver
The component that determines the terminal width to render at. Order of
precedence: explicit `--width` flag → `OH_MY_TEST_WIDTH` env var →
`shutil.get_terminal_size().columns` → 80.

---

## G. Forbidden Synonyms

These pairs of terms refer to the same concept; the **bold** one wins. Don't
introduce the other in code or docs.

| Use this              | Not this                                |
| --------------------- | --------------------------------------- |
| **Frame**             | Box, Panel, Card, Container             |
| **Section**           | Group, Heading-block, Region            |
| **Badge**             | Tag, Pill, Chip, Marker                 |
| **Rule**              | Divider, Separator, Hr, Line            |
| **KV Block**          | Field block, Property list, Detail row  |
| **Payload Block**     | JSON block, Object dump, Body block     |
| **Tracelog**          | Stacktrace, Pretty traceback, Trace box |
| **Style**             | Theme (Theme is internal-only)          |
| **Context**           | Mode, Profile, Preset                   |
| **Bridge**            | Adapter, Plugin, Hook, Integration      |
| **Install**           | Setup, Activate, Bootstrap, Init        |
| **Record**            | Event, Entry, Item, Message             |
| **Markdown Sidecar**  | Markdown export, MD file, Companion doc |

If a word in this column appears in code review, the reviewer renames it.

---

## H. Tense and Voice in Rendered Output

To keep agent-readable output predictable, all label text follows fixed rules:

- **Section titles** are uppercase, no punctuation: `BUILD PHASE`,
  `CRITICAL ERROR SUMMARY`.
- **Badge labels** are lowercase, single word: `ok`, `error`, `retry`.
- **KV keys** are lowercase, snake_case: `status_code`, `error_path`,
  not `Status Code` or `errorPath`.
- **KV values** are rendered verbatim from the source — never reformatted,
  never re-cased, never truncated unless `--payload preview`.

A renderer that violates these rules is a bug, not a style choice.

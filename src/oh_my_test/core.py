"""Plain-text rendering primitives for oh-my-test."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal
import json
import textwrap

from .config import Context, Theme
from .parser import (
    ArtifactNotice,
    BadgeKind,
    HttpFailure,
    LogRecord,
    PayloadMode,
    PayloadRecord,
    PhaseEvent,
    Record,
    TracebackData,
)


@dataclass(frozen=True)
class Renderer:
    """Render Records to deterministic plain text."""

    theme: Theme
    context: Context
    width: int

    def render(self, records: list[Record]) -> str:
        rendered: list[str] = []
        for record in records:
            if isinstance(record, HttpFailure):
                rendered.append(http_failure(record, theme=self.theme, width=self.width))
            elif isinstance(record, TracebackData):
                rendered.append(tracelog(record, theme=self.theme, width=self.width))
            elif isinstance(record, PayloadRecord):
                rendered.append(f"{badge(record.badge, theme=self.theme)} {record.label}")
                rendered.append(payload_block(record.payload, mode="full", theme=self.theme, width=self.width))
            elif isinstance(record, LogRecord):
                rendered.append(f"[{record.level}] {record.message}")
            elif isinstance(record, PhaseEvent):
                rendered.append(phase_header(record.name, record.status, theme=self.theme, width=self.width))
            elif isinstance(record, ArtifactNotice):
                rendered.append(artifact_notice(record.path, record.label, theme=self.theme, width=self.width))
        return "\n\n".join(part.rstrip() for part in rendered if part)


def badge(kind: BadgeKind, *, theme: Theme) -> str:
    label = theme.badges[kind]["label"]
    return f"[{label}]"


def rule(thickness: Literal["thin", "thick", "double"], width: int, *, theme: Theme) -> str:
    glyph_key = {
        "thin": "rule_thin",
        "thick": "rule_thick",
        "double": "rule_double",
    }[thickness]
    glyph = theme.glyphs[glyph_key]
    return glyph * width


def section(title: str, body: str, *, theme: Theme, width: int) -> str:
    return "\n".join((title.upper(), rule("thin", width, theme=theme), body.rstrip()))


def frame(title: str, body: str, *, theme: Theme, width: int) -> str:
    top = theme.glyphs["frame_corner_tl"] + rule("thick", width - 2, theme=theme) + theme.glyphs["frame_corner_tr"]
    bottom = theme.glyphs["frame_corner_bl"] + rule("thick", width - 2, theme=theme) + theme.glyphs["frame_corner_br"]
    side = theme.glyphs["frame_side"]
    lines = [top, _frame_line(title.upper(), side, width)]
    for line in body.rstrip().splitlines():
        lines.append(_frame_line(line, side, width))
    lines.append(bottom)
    return "\n".join(lines)


def kv_block(rows: list[tuple[str, str]], *, indent: int = 2, theme: Theme, width: int) -> str:
    del theme, width
    if not rows:
        return ""
    key_width = max(len(key) for key, _value in rows)
    prefix = " " * indent
    return "\n".join(f"{prefix}{key:<{key_width}} : {value}" for key, value in rows)


def payload_block(data: Any, *, mode: PayloadMode, theme: Theme, width: int) -> str:
    prepared = _prepare_payload(data, mode=mode, theme=theme)
    text = json.dumps(prepared, indent=2, sort_keys=True)
    return "\n".join(_wrap_line(line, width) for line in text.splitlines())


def tracelog(tb: TracebackData, *, theme: Theme, width: int) -> str:
    lines = [rule("thick", width, theme=theme)]
    for trace_frame in tb.frames:
        lines.append(f"{trace_frame.filename}:{trace_frame.lineno} in {trace_frame.function}")
        if trace_frame.source_line:
            lines.append(f"  {trace_frame.source_line}")
    message = f"{tb.exception_type}: {tb.exception_message}".rstrip()
    lines.append(message)
    if tb.cause is not None:
        lines.append("Caused by:")
        lines.append(tracelog(tb.cause, theme=theme, width=width))
    return "\n".join(lines)


def http_failure(failure: HttpFailure, *, theme: Theme, width: int) -> str:
    del width
    rows: list[tuple[str, str]] = []
    if failure.method:
        rows.append(("method", failure.method))
    if failure.url:
        rows.append(("url", failure.url))
    rows.extend(
        [
            ("status", str(failure.status)),
            ("title", failure.title or ""),
            ("code", failure.code or ""),
            ("path", failure.path or ""),
            ("detail", failure.detail),
        ]
    )
    return section("http failure", kv_block(rows, theme=theme, width=80), theme=theme, width=80)


def phase_header(name: str, status: BadgeKind | None, *, theme: Theme, width: int) -> str:
    del width
    if status is None:
        return f"[phase] {name}"
    return f"{badge(status, theme=theme)} {name}"


def artifact_notice(path: Path, label: str, *, theme: Theme, width: int) -> str:
    del theme, width
    return f"{label}: {path}"


def critical_error_summary(records: list[Record], *, theme: Theme, width: int) -> str:
    parts: list[str] = []
    for record in records:
        if isinstance(record, HttpFailure):
            parts.append(http_failure(record, theme=theme, width=width))
        elif isinstance(record, TracebackData):
            parts.append(tracelog(record, theme=theme, width=width))
    return frame("critical error summary", "\n\n".join(parts), theme=theme, width=width)


def _frame_line(text: str, side: str, width: int) -> str:
    available = width - 4
    clipped = text[:available]
    return f"{side} {clipped:<{available}} {side}"


def _wrap_line(line: str, width: int) -> str:
    if len(line) <= width:
        return line
    return "\n".join(textwrap.wrap(line, width=width, subsequent_indent="  ", break_long_words=False))


def _prepare_payload(data: Any, *, mode: PayloadMode, theme: Theme) -> Any:
    if mode == "redacted":
        keys = {key.lower() for key in theme.payload["redaction_keys"]}
        return _redact(data, keys)
    if mode == "preview":
        return _preview(data, theme)
    return data


def _redact(value: Any, redaction_keys: set[str]) -> Any:
    if isinstance(value, dict):
        return {
            key: "<redacted>" if str(key).lower() in redaction_keys else _redact(item, redaction_keys)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_redact(item, redaction_keys) for item in value]
    return value


def _preview(value: Any, theme: Theme) -> Any:
    if isinstance(value, str):
        limit = int(theme.payload["preview_max_string"])
        return value if len(value) <= limit else value[: limit - 3] + "..."
    if isinstance(value, list):
        limit = int(theme.payload["preview_max_array"])
        items = [_preview(item, theme) for item in value[:limit]]
        if len(value) > limit:
            items.append("...")
        return items
    if isinstance(value, dict):
        return {key: _preview(item, theme) for key, item in value.items()}
    return value

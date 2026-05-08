"""Input classification and record models for oh-my-test."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, is_dataclass
from datetime import datetime
from pathlib import Path
from types import TracebackType
from typing import Any, Literal, TypeAlias
import json
import re
import sys
import traceback


BadgeKind: TypeAlias = Literal["ok", "info", "warn", "error", "debug", "skip", "retry"]
PayloadMode: TypeAlias = Literal["full", "preview", "redacted"]

FIXED_TIMESTAMP = datetime(2026, 1, 1, 0, 0, 0)


@dataclass(frozen=True)
class LogRecord:
    level: str
    message: str
    timestamp: datetime
    logger_name: str | None
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PayloadRecord:
    badge: BadgeKind
    label: str
    payload: dict[str, Any]
    source: LogRecord


@dataclass(frozen=True)
class HttpFailure:
    method: str | None
    url: str | None
    status: int
    title: str | None
    code: str | None
    path: str | None
    detail: str
    raw: dict[str, Any]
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
    is_user_code: bool


@dataclass(frozen=True)
class PhaseEvent:
    name: str
    status: BadgeKind | None
    duration_ms: int | None


@dataclass(frozen=True)
class ArtifactNotice:
    path: Path
    label: str


Record: TypeAlias = LogRecord | PayloadRecord | HttpFailure | TracebackData | PhaseEvent | ArtifactNotice


LOG_PREFIX_RE = re.compile(r"^\[(?P<badge>[a-z]+)\]\s+(?P<label>[\w.-]+):\s+(?P<body>.*)$", re.DOTALL)
TRACEBACK_RE = re.compile(r"^Traceback \(most recent call last\):")
TRACEBACK_FRAME_RE = re.compile(r'^\s+File "(?P<filename>.+?)", line (?P<lineno>\d+), in (?P<function>.+)$')


class Parser:
    """Classify raw values into oh-my-test records."""

    def parse(self, raw: Any) -> Record:
        if isinstance(raw, (LogRecord, PayloadRecord, HttpFailure, TracebackData, PhaseEvent, ArtifactNotice)):
            return raw
        if isinstance(raw, BaseException):
            return self._parse_exception(raw)
        if isinstance(raw, TracebackType):
            return self._parse_traceback_type(raw)
        if isinstance(raw, str):
            return self._parse_string(raw)
        if isinstance(raw, dict):
            return self._parse_mapping(raw)
        if isinstance(raw, list):
            source = self._source(str(raw))
            return PayloadRecord(badge="info", label="list", payload={"items": unwrap_nested_json(raw)}, source=source)
        return self._source(str(raw))

    def parse_many(self, values: list[Any]) -> list[Record]:
        return [self.parse(value) for value in values]

    def _parse_string(self, raw: str) -> Record:
        text = raw.strip()
        if TRACEBACK_RE.match(text):
            return self._parse_traceback_text(text)

        prefix = LOG_PREFIX_RE.match(text)
        if prefix:
            badge = _normalize_badge(prefix.group("badge"))
            label = prefix.group("label")
            body = prefix.group("body")
            source = self._source(text)
            payload = _loads_jsonish(body)
            if isinstance(payload, dict):
                unwrapped = unwrap_nested_json(payload)
                failure = self._http_failure_from_payload(unwrapped, source)
                if failure is not None:
                    return failure
                return PayloadRecord(badge=badge, label=label, payload=unwrapped, source=source)
            return LogRecord("INFO", text, FIXED_TIMESTAMP, None)

        loaded = _loads_jsonish(text)
        if isinstance(loaded, dict):
            return self._parse_mapping(loaded)
        if isinstance(loaded, list):
            return PayloadRecord("info", "list", {"items": unwrap_nested_json(loaded)}, self._source(text))
        return self._source(text)

    def _parse_mapping(self, raw: dict[str, Any]) -> Record:
        if {"level", "message"} <= raw.keys():
            source = LogRecord(
                level=str(raw.get("level") or "INFO"),
                message=str(raw.get("message") or ""),
                timestamp=_parse_timestamp(raw.get("timestamp")),
                logger_name=_optional_str(raw.get("logger_name")),
                extra=dict(raw.get("extra") or {}),
            )
            parsed = self._parse_string(source.message)
            if isinstance(parsed, (PayloadRecord, HttpFailure)):
                return _replace_source(parsed, source)
            return source

        source = self._source(json.dumps(raw, sort_keys=True))
        payload = unwrap_nested_json(raw)
        failure = self._http_failure_from_payload(payload, source)
        if failure is not None:
            return failure
        return PayloadRecord(badge="info", label="payload", payload=payload, source=source)

    def _http_failure_from_payload(self, payload: dict[str, Any], source: LogRecord) -> HttpFailure | None:
        envelope = _find_http_envelope(payload)
        if envelope is None:
            return None

        detail_info = _extract_detail_info(envelope)
        status = _extract_status(envelope)
        if status is None:
            return None

        return HttpFailure(
            method=_optional_str(payload.get("method")),
            url=_optional_str(payload.get("url")),
            status=status,
            title=_optional_str(envelope.get("title")),
            code=detail_info.get("code"),
            path=detail_info.get("path"),
            detail=detail_info.get("detail") or _optional_str(envelope.get("detail")) or "",
            raw=payload,
            source=source,
        )

    def _parse_traceback_text(self, text: str) -> TracebackData:
        lines = text.splitlines()
        frames: list[TracebackFrame] = []
        index = 0
        while index < len(lines):
            match = TRACEBACK_FRAME_RE.match(lines[index])
            if match:
                source_line = lines[index + 1].strip() if index + 1 < len(lines) else None
                frames.append(
                    TracebackFrame(
                        filename=match.group("filename"),
                        lineno=int(match.group("lineno")),
                        function=match.group("function"),
                        source_line=source_line,
                        is_user_code=False,
                    )
                )
                index += 2
                continue
            index += 1

        exception_type = "Exception"
        exception_message = ""
        for line in reversed(lines):
            if line and not line.startswith(" ") and not TRACEBACK_RE.match(line):
                if ":" in line:
                    exception_type, exception_message = line.split(":", 1)
                    exception_message = exception_message.strip()
                else:
                    exception_type = line.strip()
                break

        return TracebackData(
            exception_type=exception_type.strip(),
            exception_message=exception_message,
            frames=_mark_user_frame(list(reversed(frames))),
        )

    def _parse_exception(self, exc: BaseException) -> TracebackData:
        data = self._parse_traceback_type(exc.__traceback__, type(exc).__name__, str(exc))
        linked = exc.__cause__ or exc.__context__
        if linked is None:
            return data
        return TracebackData(
            exception_type=data.exception_type,
            exception_message=data.exception_message,
            frames=data.frames,
            cause=self._parse_exception(linked),
        )

    def _parse_traceback_type(
        self,
        tb: TracebackType | None,
        exception_type: str = "Traceback",
        exception_message: str = "",
    ) -> TracebackData:
        extracted = traceback.extract_tb(tb) if tb is not None else []
        frames = [
            TracebackFrame(
                filename=frame.filename,
                lineno=frame.lineno,
                function=frame.name,
                source_line=frame.line,
                is_user_code=False,
            )
            for frame in reversed(extracted)
        ]
        return TracebackData(
            exception_type=exception_type,
            exception_message=exception_message,
            frames=_mark_user_frame(frames),
        )

    def _source(self, message: str) -> LogRecord:
        return LogRecord(level="INFO", message=message, timestamp=FIXED_TIMESTAMP, logger_name=None)


def unwrap_nested_json(value: Any, max_depth: int = 6) -> Any:
    if max_depth <= 0:
        return value
    if isinstance(value, str):
        candidate = value.strip()
        if candidate.startswith(("{", "[")) and candidate.endswith(("}", "]")):
            try:
                inner = json.loads(candidate)
            except json.JSONDecodeError:
                return value
            return unwrap_nested_json(inner, max_depth - 1)
        return value
    if isinstance(value, dict):
        return {key: unwrap_nested_json(item, max_depth - 1) for key, item in value.items()}
    if isinstance(value, list):
        return [unwrap_nested_json(item, max_depth - 1) for item in value]
    return value


def site_packages_roots() -> tuple[str, ...]:
    return tuple(path for path in sys.path if "site-packages" in path) + (
        f"{sys.prefix}/lib",
        f"{sys.base_prefix}/lib",
    )


def record_to_dict(record: Record) -> dict[str, Any]:
    data = asdict(record) if is_dataclass(record) else dict(record)
    return _json_ready(data)


def _json_ready(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dict):
        return {key: _json_ready(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_ready(item) for item in value]
    return value


def _loads_jsonish(text: str) -> Any:
    candidate = text.strip()
    if not (candidate.startswith(("{", "[")) and candidate.endswith(("}", "]"))):
        return text
    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        return text


def _normalize_badge(value: str) -> BadgeKind:
    return value if value in {"ok", "info", "warn", "error", "debug", "skip", "retry"} else "info"


def _parse_timestamp(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            return FIXED_TIMESTAMP
    return FIXED_TIMESTAMP


def _optional_str(value: Any) -> str | None:
    if value is None:
        return None
    return str(value)


def _replace_source(record: PayloadRecord | HttpFailure, source: LogRecord) -> PayloadRecord | HttpFailure:
    if isinstance(record, PayloadRecord):
        return PayloadRecord(record.badge, record.label, record.payload, source)
    return HttpFailure(
        method=record.method,
        url=record.url,
        status=record.status,
        title=record.title,
        code=record.code,
        path=record.path,
        detail=record.detail,
        raw=record.raw,
        source=source,
    )


def _find_http_envelope(payload: dict[str, Any]) -> dict[str, Any] | None:
    candidates: list[dict[str, Any]] = [payload]
    for key in ("error", "response", "body"):
        value = payload.get(key)
        if isinstance(value, dict):
            candidates.append(value)

    for candidate in candidates:
        keys = set(candidate)
        if {"type", "title", "status"} <= keys:
            return candidate
        if "o:errorDetails" in keys:
            return candidate
        if "detail" in keys and ("status_code" in keys or _looks_like_detail_failure(candidate["detail"])):
            return candidate
    return None


def _looks_like_detail_failure(detail: Any) -> bool:
    if isinstance(detail, list):
        return True
    if isinstance(detail, dict):
        return True
    return False


def _extract_status(envelope: dict[str, Any]) -> int | None:
    for key in ("status", "status_code"):
        value = envelope.get(key)
        if isinstance(value, int):
            return value
        if isinstance(value, str) and value.isdigit():
            return int(value)
    if "o:errorDetails" in envelope:
        return 400
    return None


def _extract_detail_info(envelope: dict[str, Any]) -> dict[str, str | None]:
    detail = envelope.get("detail")
    if isinstance(detail, list) and detail:
        detail = detail[0]
    if isinstance(detail, dict):
        return {
            "detail": _optional_str(detail.get("msg") or detail.get("detail")),
            "code": _optional_str(detail.get("code") or detail.get("type")),
            "path": _format_path(detail.get("loc") or detail.get("path")),
        }
    if isinstance(detail, str):
        return {"detail": detail, "code": None, "path": None}

    errors = envelope.get("o:errorDetails")
    if isinstance(errors, list) and errors:
        first = errors[0]
        if isinstance(first, dict):
            return {
                "detail": _optional_str(first.get("detail")),
                "code": _optional_str(first.get("o:errorCode")),
                "path": _optional_str(first.get("o:errorPath")),
            }

    return {"detail": None, "code": None, "path": None}


def _format_path(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, (list, tuple)):
        return ".".join(str(item) for item in value)
    return str(value)


def _mark_user_frame(frames: list[TracebackFrame]) -> list[TracebackFrame]:
    roots = site_packages_roots()
    marked: list[TracebackFrame] = []
    user_marked = False
    for frame in frames:
        is_user = not user_marked and not any(frame.filename.startswith(root) for root in roots)
        marked.append(
            TracebackFrame(
                filename=frame.filename,
                lineno=frame.lineno,
                function=frame.function,
                source_line=frame.source_line,
                is_user_code=is_user,
            )
        )
        if is_user:
            user_marked = True
    return marked

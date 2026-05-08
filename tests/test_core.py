from __future__ import annotations

from pathlib import Path

from oh_my_test.core import (
    Renderer,
    artifact_notice,
    badge,
    critical_error_summary,
    frame,
    http_failure,
    kv_block,
    payload_block,
    phase_header,
    rule,
    section,
    tracelog,
)
from oh_my_test.parser import (
    ArtifactNotice,
    HttpFailure,
    LogRecord,
    PayloadRecord,
    PhaseEvent,
    TracebackData,
    TracebackFrame,
    FIXED_TIMESTAMP,
)
from conftest import assert_snapshot


def test_primitives_match_snapshots(plain_theme, width: int) -> None:
    theme, _context = plain_theme
    failure = _failure()
    trace = _trace()

    cases = {
        "badge": badge("ok", theme=theme),
        "rule": rule("thin", 12, theme=theme),
        "section": section("build phase", "ready", theme=theme, width=24),
        "frame": frame("summary", "body", theme=theme, width=24),
        "kv_block": kv_block([("status", "400"), ("code", "USER_ERROR")], theme=theme, width=width),
        "payload_block": payload_block({"b": 2, "a": "one"}, mode="full", theme=theme, width=width),
        "tracelog": tracelog(trace, theme=theme, width=40),
        "http_failure": http_failure(failure, theme=theme, width=width),
        "phase_header": phase_header("test", "ok", theme=theme, width=width),
        "artifact_notice": artifact_notice(Path("run.md"), "terminal output markdown", theme=theme, width=width),
        "critical_error_summary": critical_error_summary([failure, trace], theme=theme, width=60),
    }

    for name, value in cases.items():
        assert_snapshot(name, value)


def test_renderer_mixed_records(plain_theme, width: int) -> None:
    theme, context = plain_theme
    records = [
        LogRecord("INFO", "plain log", FIXED_TIMESTAMP, None),
        PayloadRecord("debug", "payload", {"answer": 42}, LogRecord("INFO", "payload", FIXED_TIMESTAMP, None)),
        _failure(),
        _trace(),
        PhaseEvent("test", "ok", 12),
        ArtifactNotice(Path("run.md"), "terminal output markdown"),
    ]

    output = Renderer(theme, context, width).render(records)

    assert "[INFO] plain log" in output
    assert "HTTP FAILURE" in output
    assert "ValueError: bad value" in output
    assert "terminal output markdown: run.md" in output


def _failure() -> HttpFailure:
    source = LogRecord("INFO", "post.fail", FIXED_TIMESTAMP, None)
    return HttpFailure(
        method="POST",
        url="https://example.test/invoice",
        status=400,
        title="Bad Request",
        code="USER_ERROR",
        path="item.items[0]",
        detail="Invalid item.",
        raw={"status": 400},
        source=source,
    )


def _trace() -> TracebackData:
    return TracebackData(
        exception_type="ValueError",
        exception_message="bad value",
        frames=[
            TracebackFrame("/work/app.py", 10, "main", "raise ValueError()", True),
            TracebackFrame("/venv/site-packages/lib.py", 5, "call", "main()", False),
        ],
    )

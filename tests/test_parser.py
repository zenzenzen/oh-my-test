from __future__ import annotations

import json
from pathlib import Path

from oh_my_test.parser import (
    HttpFailure,
    Parser,
    TracebackData,
    record_to_dict,
    unwrap_nested_json,
)


def test_unwrap_nested_json_recurses() -> None:
    raw = {"outer": "{\"inner\": \"[1, 2]\"}"}

    assert unwrap_nested_json(raw) == {"outer": {"inner": [1, 2]}}


def test_unwrap_nested_json_passthrough_for_invalid_json() -> None:
    assert unwrap_nested_json("{not-json}") == "{not-json}"


def test_unwrap_nested_json_respects_max_depth() -> None:
    raw = "{\"one\": \"{\\\"two\\\": true}\"}"

    assert unwrap_nested_json(raw, max_depth=1) == {"one": "{\"two\": true}"}


def test_http_envelope_signatures() -> None:
    parser = Parser()

    rfc = parser.parse({"type": "about:blank", "title": "Bad Request", "status": 400, "detail": "bad"})
    fastapi = parser.parse({"detail": [{"loc": ["body", "name"], "msg": "missing", "type": "value_error"}], "status_code": 422})
    drf = parser.parse({"detail": "denied", "status_code": 403})
    netsuite = parser.parse({"o:errorDetails": [{"detail": "bad item", "o:errorPath": "item.items[0]", "o:errorCode": "USER_ERROR"}]})

    assert isinstance(rfc, HttpFailure)
    assert rfc.status == 400
    assert isinstance(fastapi, HttpFailure)
    assert fastapi.path == "body.name"
    assert isinstance(drf, HttpFailure)
    assert drf.detail == "denied"
    assert isinstance(netsuite, HttpFailure)
    assert netsuite.code == "USER_ERROR"


def test_traceback_text_parsing_marks_deepest_user_frame() -> None:
    text = (
        "Traceback (most recent call last):\n"
        "  File \"/tmp/project/.venv/lib/python3.12/site-packages/lib.py\", line 4, in call\n"
        "    fail()\n"
        "  File \"/tmp/project/app.py\", line 9, in main\n"
        "    call()\n"
        "ValueError: bad\n"
    )

    record = Parser().parse(text)

    assert isinstance(record, TracebackData)
    assert record.frames[0].filename == "/tmp/project/app.py"
    assert record.frames[0].is_user_code is True
    assert record.exception_type == "ValueError"


def test_base_exception_parsing_includes_cause() -> None:
    parser = Parser()

    try:
        try:
            raise KeyError("root")
        except KeyError as exc:
            raise RuntimeError("wrapped") from exc
    except RuntimeError as exc:
        record = parser.parse(exc)

    assert isinstance(record, TracebackData)
    assert record.exception_type == "RuntimeError"
    assert record.cause is not None
    assert record.cause.exception_type == "KeyError"
    assert any(frame.is_user_code for frame in record.frames)


def test_netsuite_failure_golden() -> None:
    fixture = json.loads(Path("examples/netsuite_failure.json").read_text(encoding="utf-8"))
    records = Parser().parse_many(fixture)
    golden = json.loads(Path("tests/snapshots/parser/netsuite_failure.json").read_text(encoding="utf-8"))

    assert [record_to_dict(record) for record in records] == golden

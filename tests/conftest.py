from __future__ import annotations

from pathlib import Path
import re

import pytest

from oh_my_test.config import load_config


ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


@pytest.fixture(autouse=True)
def no_color(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NO_COLOR", "1")


@pytest.fixture
def plain_theme():
    _style, theme, context = load_config("default")
    return theme, context


@pytest.fixture
def width() -> int:
    return 80


def strip_ansi(value: str) -> str:
    return ANSI_RE.sub("", value)


def assert_snapshot(name: str, value: str) -> None:
    path = Path("tests/snapshots/ci") / f"{name}.txt"
    assert strip_ansi(value).rstrip() + "\n" == path.read_text(encoding="utf-8")

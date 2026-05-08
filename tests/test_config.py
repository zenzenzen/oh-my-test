from __future__ import annotations

from pathlib import Path

import pytest

from oh_my_test.config import CATALOG_KINDS, load_config


def test_default_loads_with_complete_catalog() -> None:
    style, theme, context = load_config("default")

    assert style.name == "default"
    assert context.name == "debug"
    assert theme.missing_catalog_entries() == ()


def test_bold_debug_extends_default() -> None:
    style, theme, _context = load_config("bold-debug")

    assert style.name == "bold-debug"
    assert style.extends == "default"
    assert theme.width["default"] == 100
    assert theme.width["max"] == 140
    assert theme.colors["http.status_4xx"] == "bold yellow on grey15"
    assert theme.missing_catalog_entries() == ()


def test_overrides_apply_home_then_project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / "home"
    project = tmp_path / "project"
    home_config = home / ".config" / "oh-my-test"
    home_config.mkdir(parents=True)
    project.mkdir()
    (home_config / "style.toml").write_text(
        '[colors]\n"kv.value" = "home white"\n',
        encoding="utf-8",
    )
    (project / "oh-my-test.toml").write_text(
        '[colors]\n"kv.value" = "project white"\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(Path, "home", lambda: home)
    monkeypatch.chdir(project)

    _style, theme, _context = load_config("default")

    assert theme.colors["kv.value"] == "project white"


def test_unknown_style_lists_known_styles() -> None:
    with pytest.raises(ValueError, match="default"):
        load_config("not-a-style")


def test_extends_depth_limit(tmp_path: Path) -> None:
    previous = "default"
    for index in range(5):
        name = f"style-{index}"
        path = tmp_path / f"{name}.toml"
        path.write_text(
            f'[meta]\nname = "{name}"\ndescription = "{name}"\nextends = "{previous}"\n',
            encoding="utf-8",
        )
        previous = str(path)

    with pytest.raises(ValueError, match="depth exceeds 4"):
        load_config(previous)


def test_token_catalog_complete_for_builtins() -> None:
    for name in ("default", "bold-debug"):
        _style, theme, _context = load_config(name)
        resolved = set(CATALOG_KINDS) - set(theme.missing_catalog_entries())
        assert resolved == set(CATALOG_KINDS)

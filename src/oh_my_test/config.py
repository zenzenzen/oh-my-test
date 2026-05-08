"""Configuration loading for oh-my-test styles."""

from __future__ import annotations

from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Any
import copy
import tomllib

from pydantic import BaseModel, ConfigDict, ValidationError, field_validator


TOKEN_KINDS: frozenset[str] = frozenset(
    {
        "frame.title",
        "frame.title_pad",
        "frame.border",
        "frame.rule",
        "section.title",
        "section.label",
        "kv.key",
        "kv.value",
        "kv.value_emphasis",
        "payload.brace",
        "payload.key",
        "payload.string",
        "payload.number",
        "payload.null",
        "payload.bool",
        "tracelog.user_frame",
        "tracelog.lib_frame",
        "tracelog.exception",
        "tracelog.source_line",
        "tracelog.focus_arrow",
        "http.method",
        "http.url",
        "http.status_2xx",
        "http.status_3xx",
        "http.status_4xx",
        "http.status_5xx",
        "http.title",
        "http.code",
        "http.path",
        "http.detail",
        "artifact.label",
        "artifact.path",
    }
)

BADGE_KINDS: frozenset[str] = frozenset(
    {"ok", "info", "warn", "error", "debug", "skip", "retry"}
)

GLYPH_KINDS: frozenset[str] = frozenset(
    {
        "rule_thin",
        "rule_thick",
        "rule_double",
        "frame_corner_tl",
        "frame_corner_tr",
        "frame_corner_bl",
        "frame_corner_br",
        "frame_side",
        "ellipsis",
        "focus_marker",
    }
)

BEHAVIOR_KINDS: frozenset[str] = frozenset(
    {
        "auto_unwrap_json_strings",
        "strip_double_escapes",
        "detect_http_failures",
        "mark_user_frames",
        "emphasize_status_codes",
        "status_highlight_cutoff",
        "critical_error_summary_glyphs",
        "title_bar_padding",
        "focus_marker_user_frame",
    }
)

CATALOG_KINDS: frozenset[str] = frozenset(
    {f"colors.{kind}" for kind in TOKEN_KINDS}
    | {f"badges.{kind}" for kind in BADGE_KINDS}
    | {f"glyphs.{kind}" for kind in GLYPH_KINDS}
    | {f"behavior.{kind}" for kind in BEHAVIOR_KINDS}
    | {"width.default", "width.max", "payload.default_mode", "payload.preview_max_string", "payload.preview_max_array", "payload.redaction_keys"}
)


@dataclass(frozen=True)
class Style:
    """User-facing style metadata."""

    name: str
    description: str
    extends: str = ""
    schema_version: int = 1


@dataclass(frozen=True)
class Theme:
    """Resolved display tokens and behavior for a style."""

    style: Style
    width: dict[str, int]
    glyphs: dict[str, str]
    badges: dict[str, dict[str, str]]
    colors: dict[str, str]
    payload: dict[str, Any]
    behavior: dict[str, Any]

    def missing_catalog_entries(self) -> tuple[str, ...]:
        """Return catalog entries not resolved by this theme."""

        missing: list[str] = []
        for key in sorted(TOKEN_KINDS):
            if key not in self.colors:
                missing.append(f"colors.{key}")
        for key in sorted(BADGE_KINDS):
            if key not in self.badges:
                missing.append(f"badges.{key}")
        for key in sorted(GLYPH_KINDS):
            if key not in self.glyphs:
                missing.append(f"glyphs.{key}")
        for key in sorted(BEHAVIOR_KINDS):
            if key not in self.behavior:
                missing.append(f"behavior.{key}")
        for key in ("default", "max"):
            if key not in self.width:
                missing.append(f"width.{key}")
        for key in ("default_mode", "preview_max_string", "preview_max_array", "redaction_keys"):
            if key not in self.payload:
                missing.append(f"payload.{key}")
        return tuple(missing)


@dataclass(frozen=True)
class Context:
    """Minimal context holder; behavior is implemented in later phases."""

    name: str = "debug"


class MetaModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    description: str
    extends: str = ""
    schema_version: int = 1


class WidthModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    default: int
    max: int


class BadgeModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str
    color: str


class PayloadModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    default_mode: str
    preview_max_string: int
    preview_max_array: int
    redaction_keys: list[str]


class BehaviorModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    auto_unwrap_json_strings: bool
    strip_double_escapes: bool
    detect_http_failures: bool
    mark_user_frames: bool
    emphasize_status_codes: bool
    status_highlight_cutoff: int
    critical_error_summary_glyphs: str
    title_bar_padding: int
    focus_marker_user_frame: bool


class ConfigModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    meta: MetaModel
    width: WidthModel
    glyphs: dict[str, str]
    badges: dict[str, BadgeModel]
    colors: dict[str, str]
    payload: PayloadModel
    behavior: BehaviorModel

    @field_validator("glyphs")
    @classmethod
    def validate_glyphs(cls, glyphs: dict[str, str]) -> dict[str, str]:
        missing = GLYPH_KINDS - glyphs.keys()
        if missing:
            raise ValueError(f"missing glyphs: {', '.join(sorted(missing))}")
        return glyphs

    @field_validator("badges")
    @classmethod
    def validate_badges(cls, badges: dict[str, BadgeModel]) -> dict[str, BadgeModel]:
        missing = BADGE_KINDS - badges.keys()
        if missing:
            raise ValueError(f"missing badges: {', '.join(sorted(missing))}")
        return badges

    @field_validator("colors")
    @classmethod
    def validate_colors(cls, colors: dict[str, str]) -> dict[str, str]:
        missing = TOKEN_KINDS - colors.keys()
        if missing:
            raise ValueError(f"missing colors: {', '.join(sorted(missing))}")
        return colors


def builtin_style_names() -> tuple[str, ...]:
    """Return packaged style names."""

    config_root = resources.files("oh_my_test.configs")
    names = sorted(path.name.removesuffix(".toml") for path in config_root.iterdir() if path.name.endswith(".toml"))
    return tuple(names)


def load_config(name_or_path: str | Path | Style = "default") -> tuple[Style, Theme, Context]:
    """Load a style by built-in name, path, or Style object."""

    raw = _load_base_config(name_or_path)
    raw = _apply_overrides(raw)
    model = _validate(raw)
    style = Style(
        name=model.meta.name,
        description=model.meta.description,
        extends=model.meta.extends,
        schema_version=model.meta.schema_version,
    )
    theme = Theme(
        style=style,
        width=model.width.model_dump(),
        glyphs=dict(model.glyphs),
        badges={key: value.model_dump() for key, value in model.badges.items()},
        colors=dict(model.colors),
        payload=model.payload.model_dump(),
        behavior=model.behavior.model_dump(),
    )
    return style, theme, Context()


def _load_base_config(name_or_path: str | Path | Style, seen: tuple[str, ...] = ()) -> dict[str, Any]:
    if isinstance(name_or_path, Style):
        name_or_path = name_or_path.name

    raw = _read_config(name_or_path)
    meta = raw.get("meta", {})
    parent = meta.get("extends") or ""
    if not parent:
        return raw

    if parent in seen:
        chain = " -> ".join((*seen, parent))
        raise ValueError(f"style inheritance cycle detected: {chain}")
    if len(seen) >= 4:
        chain = " -> ".join((*seen, parent))
        raise ValueError(f"style inheritance depth exceeds 4: {chain}")

    base = _load_base_config(parent, (*seen, str(name_or_path)))
    return _deep_merge(base, raw)


def _read_config(name_or_path: str | Path) -> dict[str, Any]:
    path = Path(name_or_path)
    if path.suffix == ".toml" or path.exists():
        if not path.exists():
            raise FileNotFoundError(path)
        with path.open("rb") as handle:
            return tomllib.load(handle)

    name = str(name_or_path)
    builtins = builtin_style_names()
    if name not in builtins:
        known = ", ".join(builtins)
        raise ValueError(f"unknown style {name!r}; known styles: {known}")

    config_path = resources.files("oh_my_test.configs").joinpath(f"{name}.toml")
    return tomllib.loads(config_path.read_text(encoding="utf-8"))


def _apply_overrides(raw: dict[str, Any]) -> dict[str, Any]:
    merged = copy.deepcopy(raw)
    for path in (
        Path.home() / ".config" / "oh-my-test" / "style.toml",
        Path.cwd() / "oh-my-test.toml",
    ):
        if path.exists():
            with path.open("rb") as handle:
                merged = _deep_merge(merged, tomllib.load(handle))
    return merged


def _validate(raw: dict[str, Any]) -> ConfigModel:
    try:
        return ConfigModel.model_validate(raw)
    except ValidationError as exc:
        raise ValueError(str(exc)) from exc


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result

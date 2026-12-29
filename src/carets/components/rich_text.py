"""Immutable styled rich text display with grapheme-safe wrapping and scrolling."""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Sequence

from ..layout import Size
from ..runtime import KeyMsg, Msg
from ..shell import Theme
from ..style import Style
from ..unicode import cell_width, clip_text, graphemes, visual_width
from .base import ComponentState

_ROLES = ("text", "muted", "accent", "focus", "disabled", "success", "warning", "error")


@dataclass(frozen=True)
class TextSpan:
    text: str
    role: str = "text"
    style: Style | None = None

    def __post_init__(self) -> None:
        if type(self.text) is not str:
            raise TypeError("TextSpan text must be a string")
        if self.role not in _ROLES:
            raise ValueError("Unknown theme role for TextSpan")
        if self.style is not None and type(self.style) is not Style:
            raise TypeError("TextSpan style must be a Style or None")


def _wrap_spans(
    spans: tuple[TextSpan, ...],
    theme: Theme,
    width: int | None,
    wrap: bool,
) -> list[tuple[str, str]]:
    if width == 0:
        return []
    lines: list[tuple[str, str]] = []
    styled_parts: list[str] = []
    plain_parts: list[str] = []
    line_width = 0

    def flush() -> None:
        nonlocal line_width
        lines.append(("".join(styled_parts), "".join(plain_parts)))
        styled_parts.clear()
        plain_parts.clear()
        line_width = 0

    for span in spans:
        style = span.style if span.style is not None else getattr(theme, span.role)
        sgr = style.sgr()
        normalized = span.text.replace("\r\n", "\n").replace("\r", "\n")
        for segment_index, segment in enumerate(normalized.split("\n")):
            if segment_index > 0:
                flush()
            if not segment:
                continue
            chunk_plain: list[str] = []

            for cluster in graphemes(segment):
                size = cell_width(cluster)
                if width is not None and line_width + size > width:
                    if not wrap:
                        break
                    if size > width:
                        continue
                    if chunk_plain:
                        text = "".join(chunk_plain)
                        styled_parts.append(f"{sgr}{text}\x1b[0m" if sgr else text)
                        plain_parts.append(text)
                        chunk_plain.clear()
                    flush()
                chunk_plain.append(cluster)
                line_width += size
            if chunk_plain:
                text = "".join(chunk_plain)
                styled_parts.append(f"{sgr}{text}\x1b[0m" if sgr else text)
                plain_parts.append(text)
    flush()
    if width is not None and not wrap:
        return [(clip_text(s, width), clip_text(p, width)) for s, p in lines]
    return lines


@dataclass(frozen=True)
class RichText:
    spans: tuple[TextSpan, ...] = ()
    theme: Theme = Theme()
    width: int | None = None
    height: int | None = None
    wrap: bool = True
    scroll: int = 0
    state: ComponentState = ComponentState("rich_text", "Rich text", read_only=True)

    def __post_init__(self) -> None:
        if isinstance(self.spans, Sequence) and not isinstance(self.spans, (str, bytes)):
            normalized = tuple(self.spans)
        else:
            raise TypeError("RichText spans must be a sequence of TextSpan values")
        if len(normalized) > 4096 or any(type(span) is not TextSpan for span in normalized):
            raise ValueError("RichText requires up to 4096 TextSpan values")
        if type(self.theme) is not Theme:
            raise TypeError("RichText theme must be a Theme")
        if self.width is not None and (type(self.width) is not int or not 0 <= self.width <= 4096):
            raise ValueError("RichText width must be between 0 and 4096 cells")
        if self.height is not None and (type(self.height) is not int or not 0 <= self.height <= 1024):
            raise ValueError("RichText height must be between 0 and 1024 rows")
        if type(self.wrap) is not bool:
            raise TypeError("RichText wrap must be a boolean")
        if type(self.scroll) is not int or self.scroll < 0:
            raise ValueError("RichText scroll must be a nonnegative integer")
        object.__setattr__(self, "spans", normalized)
        lines = _wrap_spans(normalized, self.theme, self.width, self.wrap)
        max_scroll = max(0, len(lines) - self.height) if self.height is not None else 0
        object.__setattr__(self, "scroll", min(self.scroll, max_scroll))

    @property
    def plain_text(self) -> str:
        return "".join(span.text for span in self.spans).replace("\r\n", "\n").replace("\r", "\n")

    def _lines(self) -> list[tuple[str, str]]:
        return _wrap_spans(self.spans, self.theme, self.width, self.wrap)

    def update(self, message: Msg) -> "RichText":
        if (
            not self.state.focused
            or self.state.disabled
            or not isinstance(message, KeyMsg)
            or message.action == "release"
            or self.height is None
        ):
            return self
        lines = self._lines()
        maximum = max(0, len(lines) - self.height)
        if not maximum:
            return self
        step = max(1, self.height)
        if message.key in ("up", "k"):
            target = max(0, self.scroll - 1)
        elif message.key in ("down", "j"):
            target = min(maximum, self.scroll + 1)
        elif message.key == "pageup":
            target = max(0, self.scroll - step)
        elif message.key == "pagedown":
            target = min(maximum, self.scroll + step)
        elif message.key == "home":
            target = 0
        elif message.key == "end":
            target = maximum
        else:
            return self
        return replace(self, scroll=target) if target != self.scroll else self

    def measure(self) -> Size:
        lines = self._lines()
        width = self.width if self.width is not None else max((visual_width(p) for _, p in lines), default=0)
        height = self.height if self.height is not None else (0 if self.width == 0 else len(lines))
        return Size(width, height)

    def view(self) -> str:
        if self.width == 0 or self.height == 0:
            return ""
        lines = self._lines()
        if self.height is not None:
            lines = lines[self.scroll : self.scroll + self.height]
        return "\n".join(styled for styled, _ in lines)

    def accessibility(self) -> str:
        plain = " ".join(self.plain_text.split())
        preview = clip_text(plain, 120) if plain else "empty"
        return f"{self.state.describe()}: {preview}"

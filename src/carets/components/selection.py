"""Immutable radio group and select menu controls."""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Sequence

from ..layout import Size
from ..runtime import KeyMsg, Msg
from ..unicode import clip_text
from .base import ComponentState, activated, text_size


def _normalize_options(options: Sequence[str], name: str) -> tuple[str, ...]:
    if not isinstance(options, Sequence) or isinstance(options, (str, bytes)):
        raise TypeError(f"{name} options must be a sequence of strings")
    result = tuple(options)
    if len(result) > 1024 or any(type(option) is not str for option in result):
        raise ValueError(f"{name} requires up to 1024 string options")
    return result


def _validate_width(width: int | None, name: str) -> None:
    if width is not None and (type(width) is not int or not 0 <= width <= 4096):
        raise ValueError(f"{name} width must be between 0 and 4096 cells")


def _state_suffix(state: ComponentState) -> str:
    return " [disabled]" if state.disabled else " [read only]" if state.read_only else ""


def _clip_line(line: str, width: int | None) -> str:
    return clip_text(line, width) if width is not None else line


@dataclass(frozen=True)
class RadioGroup:
    options: tuple[str, ...] = ()
    selected: int = 0
    cursor: int | None = None
    width: int | None = None
    state: ComponentState = ComponentState("radio_group", "Radio group")

    def __post_init__(self) -> None:
        normalized = _normalize_options(self.options, "RadioGroup")
        _validate_width(self.width, "RadioGroup")
        if type(self.selected) is not int:
            raise TypeError("RadioGroup selected index must be an integer")
        if self.cursor is not None and type(self.cursor) is not int:
            raise TypeError("RadioGroup cursor index must be an integer")
        if normalized:
            selected = max(0, min(self.selected, len(normalized) - 1))
            cursor = selected if self.cursor is None else max(0, min(self.cursor, len(normalized) - 1))
        else:
            selected = 0
            cursor = 0
        object.__setattr__(self, "options", normalized)
        object.__setattr__(self, "selected", selected)
        object.__setattr__(self, "cursor", cursor)

    @property
    def selected_option(self) -> str | None:
        return self.options[self.selected] if self.options else None

    @property
    def focused_option(self) -> str | None:
        return self.options[self.cursor] if self.options else None

    def update(self, message: Msg) -> "RadioGroup":
        if (
            not self.state.focused
            or self.state.disabled
            or not self.options
            or not isinstance(message, KeyMsg)
            or message.action == "release"
        ):
            return self
        if message.key in ("up", "k"):
            return replace(self, cursor=max(0, self.cursor - 1))
        if message.key in ("down", "j"):
            return replace(self, cursor=min(len(self.options) - 1, self.cursor + 1))
        if message.key == "home":
            return replace(self, cursor=0)
        if message.key == "end":
            return replace(self, cursor=len(self.options) - 1)
        if self.state.editable and activated(message):
            return replace(self, selected=self.cursor)
        return self

    def measure(self) -> Size:
        return text_size(self.view())

    def view(self) -> str:
        if self.width == 0:
            return ""
        suffix = _state_suffix(self.state)
        if not self.options:
            return _clip_line("  (no options)" + suffix, self.width)
        lines = []
        show_cursor = self.state.focused and not self.state.disabled
        for index, option in enumerate(self.options):
            pointer = "> " if show_cursor and index == self.cursor else "  "
            radio = "(o) " if index == self.selected else "( ) "
            line = pointer + radio + option + (suffix if index == 0 else "")
            lines.append(_clip_line(line, self.width))
        return "\n".join(lines)

    def accessibility(self) -> str:
        chosen = self.selected_option if self.options else "empty"
        return f"{self.state.describe()}: {chosen}"


@dataclass(frozen=True)
class SelectMenu:
    options: tuple[str, ...] = ()
    selected: int = 0
    highlighted: int | None = None
    opened: bool = False
    max_visible: int = 6
    offset: int = 0
    placeholder: str = "Select..."
    width: int | None = None
    state: ComponentState = ComponentState("select_menu", "Select menu")

    def __post_init__(self) -> None:
        normalized = _normalize_options(self.options, "SelectMenu")
        _validate_width(self.width, "SelectMenu")
        if type(self.selected) is not int or type(self.offset) is not int:
            raise TypeError("SelectMenu indices must be integers")
        if self.highlighted is not None and type(self.highlighted) is not int:
            raise TypeError("SelectMenu highlighted index must be an integer")
        if type(self.opened) is not bool:
            raise TypeError("SelectMenu opened flag must be a boolean")
        if type(self.max_visible) is not int or not 1 <= self.max_visible <= 128:
            raise ValueError("SelectMenu max_visible must be between 1 and 128")
        if type(self.placeholder) is not str:
            raise TypeError("SelectMenu placeholder must be a string")
        if normalized:
            selected = max(0, min(self.selected, len(normalized) - 1))
            highlighted = selected if self.highlighted is None else max(0, min(self.highlighted, len(normalized) - 1))
            max_offset = max(0, len(normalized) - self.max_visible)
            offset = max(min(self.offset, highlighted), highlighted - self.max_visible + 1)
            offset = max(0, min(offset, max_offset))
        else:
            selected = 0
            highlighted = 0
            offset = 0
        object.__setattr__(self, "options", normalized)
        object.__setattr__(self, "selected", selected)
        object.__setattr__(self, "highlighted", highlighted)
        object.__setattr__(self, "offset", offset)

    @property
    def selected_option(self) -> str | None:
        return self.options[self.selected] if self.options else None

    def update(self, message: Msg) -> "SelectMenu":
        if (
            not self.state.focused
            or self.state.disabled
            or not isinstance(message, KeyMsg)
            or message.action == "release"
        ):
            return self
        if not self.opened:
            if self.state.editable and self.options and activated(message):
                return replace(self, opened=True, highlighted=self.selected)
            return self
        if message.key == "escape":
            return replace(self, opened=False, highlighted=self.selected)
        if not self.options:
            return self
        if message.key in ("up", "k"):
            return replace(self, highlighted=max(0, self.highlighted - 1))
        if message.key in ("down", "j"):
            return replace(self, highlighted=min(len(self.options) - 1, self.highlighted + 1))
        if message.key == "pageup":
            return replace(self, highlighted=max(0, self.highlighted - self.max_visible))
        if message.key == "pagedown":
            return replace(self, highlighted=min(len(self.options) - 1, self.highlighted + self.max_visible))
        if message.key == "home":
            return replace(self, highlighted=0)
        if message.key == "end":
            return replace(self, highlighted=len(self.options) - 1)
        if self.state.editable and activated(message):
            return replace(self, selected=self.highlighted, opened=False)
        return self

    def measure(self) -> Size:
        return text_size(self.view())

    def view(self) -> str:
        if self.width == 0:
            return ""
        marker = "> " if self.state.focused and not self.state.disabled else "  "
        indicator = "[v] " if self.opened else "[>] "
        label = self.selected_option if self.options else self.placeholder
        lines = [_clip_line(marker + indicator + label + _state_suffix(self.state), self.width)]
        if self.opened:
            visible = self.options[self.offset : self.offset + self.max_visible]
            for local_index, option in enumerate(visible):
                index = self.offset + local_index
                pointer = "> " if index == self.highlighted else "  "
                chosen = "* " if index == self.selected else "  "
                lines.append(_clip_line("  " + pointer + chosen + option, self.width))
        return "\n".join(lines)

    def accessibility(self) -> str:
        phase = "open" if self.opened else "closed"
        value = self.selected_option if self.options else self.placeholder
        return f"{self.state.describe()} | {phase}: {value}"

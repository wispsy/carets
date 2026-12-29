"""Immutable multi-line grapheme-safe text area component."""
from __future__ import annotations

from dataclasses import dataclass, replace

from ..layout import Size
from ..runtime import KeyMsg, Msg
from ..unicode import cell_width, clip_text, graphemes, visual_width
from .base import ComponentState


def _boundaries(text: str) -> list[int]:
    result = [0]
    for cluster in graphemes(text):
        result.append(result[-1] + len(cluster))
    return result


def _lines(text: str) -> list[tuple[int, int, str]]:
    result: list[tuple[int, int, str]] = []
    start = 0
    while True:
        newline = text.find("\n", start)
        if newline == -1:
            result.append((start, len(text), text[start:]))
            break
        result.append((start, newline, text[start:newline]))
        start = newline + 1
    return result


def _cursor_row_col(text: str, cursor: int) -> tuple[int, int, int, int]:
    rows = _lines(text)
    for index, (start, end, content) in enumerate(rows):
        if start <= cursor <= end:
            return index, visual_width(content[: cursor - start]), start, end
    last = rows[-1]
    return len(rows) - 1, visual_width(last[2]), last[0], last[1]


def _offset_for_col(line: str, target_cells: int) -> int:
    used = 0
    offset = 0
    for cluster in graphemes(line):
        size = cell_width(cluster)
        if used + size > target_cells:
            break
        used += size
        offset += len(cluster)
    return offset


def _slice_cells(line: str, start_col: int, width: int) -> str:
    if width <= 0:
        return ""
    col = 0
    parts: list[str] = []
    used = 0
    for cluster in graphemes(line):
        size = cell_width(cluster)
        if col + size <= start_col:
            col += size
            continue
        if col < start_col:
            col += size
            continue
        if used + size > width:
            break
        parts.append(cluster)
        used += size
        col += size
    return "".join(parts)


@dataclass(frozen=True)
class TextArea:
    value: str = ""
    placeholder: str = ""
    cursor: int = 0
    width: int = 40
    height: int = 6
    scroll_y: int = 0
    scroll_x: int = 0
    state: ComponentState = ComponentState("text_area", "Text area", focused=True)

    def __post_init__(self) -> None:
        if type(self.value) is not str or type(self.placeholder) is not str:
            raise TypeError("TextArea value and placeholder must be strings")
        if type(self.width) is not int or not 0 <= self.width <= 4096:
            raise ValueError("TextArea width must be between 0 and 4096 cells")
        if type(self.height) is not int or not 0 <= self.height <= 1024:
            raise ValueError("TextArea height must be between 0 and 1024 rows")
        if any(type(v) is not int or v < 0 for v in (self.cursor, self.scroll_y, self.scroll_x)):
            raise ValueError("TextArea cursor and scroll offsets must be nonnegative integers")
        normalized = self.value.replace("\r\n", "\n").replace("\r", "\n")
        bounds = _boundaries(normalized)
        cursor = max(n for n in bounds if n <= min(self.cursor, len(normalized)))
        rows = _lines(normalized)
        row, col, _start, _end = _cursor_row_col(normalized, cursor)
        if self.height > 0:
            max_y = max(0, len(rows) - self.height)
            scroll_y = max(min(self.scroll_y, row), row - self.height + 1)
            scroll_y = max(0, min(scroll_y, max_y))
        else:
            scroll_y = 0
        if self.width > 0:
            room = max(1, self.width - (1 if self.state.focused and not self.state.disabled else 0))
            scroll_x = max(min(self.scroll_x, col), col - room + 1)
            scroll_x = max(0, scroll_x)
        else:
            scroll_x = 0
        object.__setattr__(self, "value", normalized)
        object.__setattr__(self, "cursor", cursor)
        object.__setattr__(self, "scroll_y", scroll_y)
        object.__setattr__(self, "scroll_x", scroll_x)

    @property
    def cursor_position(self) -> tuple[int, int]:
        row, col, _start, _end = _cursor_row_col(self.value, self.cursor)
        return row, col

    def update(self, message: Msg) -> "TextArea":
        if (
            not self.state.focused
            or self.state.disabled
            or not isinstance(message, KeyMsg)
            or message.action == "release"
        ):
            return self
        bounds = _boundaries(self.value)
        previous = max((n for n in bounds if n < self.cursor), default=0)
        following = min((n for n in bounds if n > self.cursor), default=len(self.value))
        rows = _lines(self.value)
        row, col, line_start, line_end = _cursor_row_col(self.value, self.cursor)
        if message.key == "left":
            return replace(self, cursor=previous)
        if message.key == "right":
            return replace(self, cursor=following)
        if message.key == "home":
            return replace(self, cursor=line_start)
        if message.key == "end":
            return replace(self, cursor=line_end)
        if message.key in ("up", "down", "pageup", "pagedown"):
            step = max(1, self.height) if "page" in message.key else 1
            delta = -step if message.key in ("up", "pageup") else step
            target_row = max(0, min(len(rows) - 1, row + delta))
            t_start, _t_end, t_line = rows[target_row]
            return replace(self, cursor=t_start + _offset_for_col(t_line, col))
        if not self.state.editable:
            return self
        if message.key == "enter":
            return replace(self, value=self.value[: self.cursor] + "\n" + self.value[self.cursor :], cursor=self.cursor + 1)
        if message.key == "backspace" and self.cursor:
            return replace(self, value=self.value[:previous] + self.value[self.cursor :], cursor=previous)
        if message.key == "delete" and self.cursor < len(self.value):
            return replace(self, value=self.value[: self.cursor] + self.value[following:])
        if message.text and not set(message.modifiers).intersection(("ctrl", "alt", "super", "meta")):
            inserted = message.text.replace("\r\n", "\n").replace("\r", "\n")
            return replace(
                self,
                value=self.value[: self.cursor] + inserted + self.value[self.cursor :],
                cursor=self.cursor + len(inserted),
            )
        return self

    def measure(self) -> Size:
        return Size(self.width, self.height)

    def view(self) -> str:
        if self.width == 0 or self.height == 0:
            return ""
        show_cursor = self.state.focused and not self.state.disabled
        if not self.value:
            text = ("|" if show_cursor else "") + self.placeholder
            return clip_text(text, self.width)
        rows = _lines(self.value)
        cur_row, _cur_col, _start, _end = _cursor_row_col(self.value, self.cursor)
        rendered: list[str] = []
        for index in range(self.scroll_y, min(len(rows), self.scroll_y + self.height)):
            start, _end, line = rows[index]
            if show_cursor and index == cur_row:
                rel = self.cursor - start
                before = _slice_cells(line[:rel], self.scroll_x, max(0, self.width - 1))
                remaining = max(0, self.width - visual_width(before) - 1)
                after = _slice_cells(line[rel:], max(0, self.scroll_x - visual_width(line[:rel])), remaining)
                rendered.append(clip_text(before + "|" + after, self.width))
            else:
                rendered.append(clip_text(_slice_cells(line, self.scroll_x, self.width), self.width))
        return "\n".join(rendered)

    def accessibility(self) -> str:
        rows = _lines(self.value)
        row, col, _start, _end = _cursor_row_col(self.value, self.cursor)
        preview = clip_text(" ".join(self.value.split()) if self.value else self.placeholder or "empty", 80)
        return f"{self.state.describe()} | line {row + 1}, col {col + 1} | {len(rows)} lines | {preview}"

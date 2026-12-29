"""Immutable file picker control over caller-supplied directory snapshots."""
from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Sequence

from ..layout import Size
from ..runtime import KeyMsg, Msg
from ..unicode import clip_text
from .base import ComponentState, activated


@dataclass(frozen=True)
class FileEntry:
    name: str
    path: str
    is_dir: bool = False
    size: int | None = None

    def __post_init__(self) -> None:
        if type(self.name) is not str or not self.name:
            raise ValueError("FileEntry requires a non-empty name")
        if type(self.path) is not str or not self.path:
            raise ValueError("FileEntry requires a non-empty path")
        if type(self.is_dir) is not bool:
            raise TypeError("FileEntry is_dir must be a boolean")
        if self.size is not None and (type(self.size) is not int or self.size < 0):
            raise ValueError("FileEntry size must be a nonnegative integer or None")


def list_directory(path: str | Path, *, include_hidden: bool = False, limit: int = 512) -> tuple[FileEntry, ...]:
    """Read a bounded, sorted snapshot of direct entries without recursion."""
    if type(include_hidden) is not bool:
        raise TypeError("include_hidden must be a boolean")
    if type(limit) is not int or not 1 <= limit <= 4096:
        raise ValueError("limit must be between 1 and 4096")
    root = Path(path)
    items: list[FileEntry] = []
    for child in root.iterdir():
        if not include_hidden and child.name.startswith("."):
            continue
        is_dir = child.is_dir()
        size: int | None = None
        if not is_dir:
            try:
                size = child.stat().st_size
            except OSError:
                size = None
        items.append(FileEntry(child.name, str(child), is_dir=is_dir, size=size))
    items.sort(key=lambda entry: (not entry.is_dir, entry.name.casefold(), entry.name))
    return tuple(items[:limit])


def _parent_directory(directory: str) -> str:
    if "\\" in directory or (len(directory) >= 2 and directory[1] == ":"):
        return str(PureWindowsPath(directory).parent)
    return str(PurePosixPath(directory).parent)


def _format_size(size: int | None) -> str:
    if size is None:
        return ""
    if size < 1024:
        return f" ({size}B)"
    if size < 1024 * 1024:
        return f" ({size // 1024}KB)"
    return f" ({size // (1024 * 1024)}MB)"


@dataclass(frozen=True)
class FilePicker:
    directory: str = "."
    entries: tuple[FileEntry, ...] = ()
    selected: int = 0
    offset: int = 0
    width: int = 40
    height: int = 10
    show_hidden: bool = False
    selected_path: str | None = None
    opened_directory: str | None = None
    state: ComponentState = ComponentState("file_picker", "File picker")

    def __post_init__(self) -> None:
        if type(self.directory) is not str or not self.directory:
            raise ValueError("FilePicker directory must be a non-empty string")
        if not isinstance(self.entries, Sequence) or isinstance(self.entries, (str, bytes)):
            raise TypeError("FilePicker entries must be a sequence of FileEntry")
        normalized = tuple(self.entries)
        if len(normalized) > 4096 or any(type(entry) is not FileEntry for entry in normalized):
            raise ValueError("FilePicker requires up to 4096 FileEntry values")
        if type(self.width) is not int or not 0 <= self.width <= 4096:
            raise ValueError("FilePicker width must be between 0 and 4096 cells")
        if type(self.height) is not int or not 0 <= self.height <= 1024:
            raise ValueError("FilePicker height must be between 0 and 1024 rows")
        if type(self.show_hidden) is not bool:
            raise TypeError("FilePicker show_hidden must be a boolean")
        if any(type(v) is not int or v < 0 for v in (self.selected, self.offset)):
            raise ValueError("FilePicker indices must be nonnegative integers")
        object.__setattr__(self, "entries", normalized)
        visible = self.visible_entries
        if visible:
            selected = min(self.selected, len(visible) - 1)
            room = max(1, self.height - 1)
            max_offset = max(0, len(visible) - room)
            offset = max(min(self.offset, selected), selected - room + 1)
            offset = max(0, min(offset, max_offset))
        else:
            selected = 0
            offset = 0
        object.__setattr__(self, "selected", selected)
        object.__setattr__(self, "offset", offset)

    @property
    def visible_entries(self) -> tuple[FileEntry, ...]:
        if self.show_hidden:
            return self.entries
        return tuple(entry for entry in self.entries if not entry.name.startswith("."))

    @property
    def current_entry(self) -> FileEntry | None:
        visible = self.visible_entries
        return visible[self.selected] if visible else None

    def with_entries(self, directory: str, entries: Sequence[FileEntry]) -> "FilePicker":
        return replace(self, directory=directory, entries=tuple(entries), selected=0, offset=0, opened_directory=None)

    def update(self, message: Msg) -> "FilePicker":
        if (
            not self.state.focused
            or self.state.disabled
            or not isinstance(message, KeyMsg)
            or message.action == "release"
        ):
            return self
        visible = self.visible_entries
        room = max(1, self.height - 1)
        if message.key in ("up", "k") and visible:
            return replace(self, selected=max(0, self.selected - 1))
        if message.key in ("down", "j") and visible:
            return replace(self, selected=min(len(visible) - 1, self.selected + 1))
        if message.key == "pageup" and visible:
            return replace(self, selected=max(0, self.selected - room))
        if message.key == "pagedown" and visible:
            return replace(self, selected=min(len(visible) - 1, self.selected + room))
        if message.key == "home" and visible:
            return replace(self, selected=0)
        if message.key == "end" and visible:
            return replace(self, selected=len(visible) - 1)
        if not self.state.editable:
            return self
        if message.key == "." or (message.text == "." and not message.modifiers):
            return replace(self, show_hidden=not self.show_hidden, selected=0, offset=0)
        if message.key in ("left", "h", "backspace"):
            return replace(self, opened_directory=_parent_directory(self.directory))
        if not visible:
            return self
        current = visible[self.selected]
        if message.key in ("right", "l"):
            return replace(self, opened_directory=current.path) if current.is_dir else self
        if activated(message):
            if current.is_dir:
                return replace(self, opened_directory=current.path)
            return replace(self, selected_path=current.path)
        return self

    def measure(self) -> Size:
        return Size(self.width, self.height)

    def view(self) -> str:
        if self.width == 0 or self.height == 0:
            return ""
        suffix = " [disabled]" if self.state.disabled else " [read only]" if self.state.read_only else ""
        lines = [clip_text(self.directory + suffix, self.width)]
        if self.height == 1:
            return "\n".join(lines)
        visible = self.visible_entries
        if not visible:
            lines.append(clip_text("  (empty)", self.width))
            return "\n".join(lines)
        show_cursor = self.state.focused and not self.state.disabled
        window = visible[self.offset : self.offset + max(0, self.height - 1)]
        for local_index, entry in enumerate(window):
            index = self.offset + local_index
            pointer = "> " if show_cursor and index == self.selected else "  "
            tag = "[D] " if entry.is_dir else "[F] "
            size = "" if entry.is_dir else _format_size(entry.size)
            lines.append(clip_text(pointer + tag + entry.name + size, self.width))
        return "\n".join(lines[: self.height])

    def accessibility(self) -> str:
        current = self.current_entry
        item = f"{'dir' if current.is_dir else 'file'} {current.name}" if current else "empty"
        chosen = f", selected {self.selected_path}" if self.selected_path else ""
        return f"{self.state.describe()} | {self.directory} | {item}{chosen}"

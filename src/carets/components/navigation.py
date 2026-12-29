"""Immutable command palette, tree, and tab navigation controls."""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Sequence

from ..layout import Size
from ..runtime import KeyMsg, Msg
from ..unicode import clip_text, graphemes, visual_width
from .base import ComponentState, text_size


def _state_suffix(state: ComponentState) -> str:
    return " [disabled]" if state.disabled else " [read only]" if state.read_only else ""


def _validate_width(width: int | None, name: str) -> None:
    if width is not None and (type(width) is not int or not 0 <= width <= 4096):
        raise ValueError(f"{name} width must be between 0 and 4096 cells")


def _clip(line: str, width: int | None) -> str:
    return clip_text(line, width) if width is not None else line


def _boundaries(text: str) -> list[int]:
    result = [0]
    for cluster in graphemes(text):
        result.append(result[-1] + len(cluster))
    return result


@dataclass(frozen=True)
class CommandItem:
    id: str
    label: str
    description: str = ""
    shortcut: str = ""
    enabled: bool = True

    def __post_init__(self) -> None:
        if type(self.id) is not str or not self.id or len(self.id) > 128:
            raise ValueError("CommandItem requires a bounded non-empty id")
        if type(self.label) is not str or not self.label:
            raise ValueError("CommandItem requires a non-empty label")
        if type(self.description) is not str or type(self.shortcut) is not str:
            raise TypeError("CommandItem description and shortcut must be strings")
        if type(self.enabled) is not bool:
            raise TypeError("CommandItem enabled must be a boolean")


@dataclass(frozen=True)
class CommandPalette:
    commands: tuple[CommandItem, ...] = ()
    query: str = ""
    cursor: int | None = None
    selected: int = 0
    opened: bool = True
    max_visible: int = 8
    offset: int = 0
    last_command_id: str | None = None
    activations: int = 0
    placeholder: str = "Type a command..."
    width: int | None = None
    state: ComponentState = ComponentState("command_palette", "Command palette")

    def __post_init__(self) -> None:
        if not isinstance(self.commands, Sequence) or isinstance(self.commands, (str, bytes)):
            raise TypeError("CommandPalette commands must be a sequence of CommandItem")
        normalized = tuple(self.commands)
        if len(normalized) > 1024 or any(type(item) is not CommandItem for item in normalized):
            raise ValueError("CommandPalette requires up to 1024 CommandItem values")
        if len({item.id for item in normalized}) != len(normalized):
            raise ValueError("CommandPalette command ids must be unique")
        if type(self.query) is not str or type(self.placeholder) is not str:
            raise TypeError("CommandPalette query and placeholder must be strings")
        if type(self.opened) is not bool:
            raise TypeError("CommandPalette opened flag must be a boolean")
        if type(self.max_visible) is not int or not 1 <= self.max_visible <= 128:
            raise ValueError("CommandPalette max_visible must be between 1 and 128")
        if type(self.selected) is not int or type(self.offset) is not int:
            raise TypeError("CommandPalette indices must be integers")
        if type(self.activations) is not int or self.activations < 0:
            raise ValueError("CommandPalette activations must be a nonnegative integer")
        _validate_width(self.width, "CommandPalette")
        bounds = _boundaries(self.query)
        raw_cursor = len(self.query) if self.cursor is None else self.cursor
        if type(raw_cursor) is not int:
            raise TypeError("CommandPalette cursor must be an integer")
        cursor = max(n for n in bounds if n <= max(0, min(raw_cursor, len(self.query))))
        object.__setattr__(self, "commands", normalized)
        object.__setattr__(self, "cursor", cursor)
        matches = self.filtered_commands
        if matches:
            selected = max(0, min(self.selected, len(matches) - 1))
            max_offset = max(0, len(matches) - self.max_visible)
            offset = max(min(self.offset, selected), selected - self.max_visible + 1)
            offset = max(0, min(offset, max_offset))
        else:
            selected = 0
            offset = 0
        object.__setattr__(self, "selected", selected)
        object.__setattr__(self, "offset", offset)

    @property
    def filtered_commands(self) -> tuple[CommandItem, ...]:
        needle = self.query.strip().lower()
        if not needle:
            return self.commands
        ranked: list[tuple[int, int, CommandItem]] = []
        for index, item in enumerate(self.commands):
            label = item.label.lower()
            ident = item.id.lower()
            desc = item.description.lower()
            if label == needle or ident == needle:
                ranked.append((0, index, item))
            elif label.startswith(needle) or ident.startswith(needle):
                ranked.append((1, index, item))
            elif needle in label or needle in ident:
                ranked.append((2, index, item))
            elif needle in desc:
                ranked.append((3, index, item))
        ranked.sort(key=lambda row: (row[0], row[1]))
        return tuple(item for _, _, item in ranked)

    @property
    def selected_command(self) -> CommandItem | None:
        matches = self.filtered_commands
        return matches[self.selected] if matches else None

    def update(self, message: Msg) -> "CommandPalette":
        if (
            not self.state.focused
            or self.state.disabled
            or not isinstance(message, KeyMsg)
            or message.action == "release"
        ):
            return self
        if not self.opened:
            return self
        if message.key == "escape":
            return replace(self, opened=False)
        matches = self.filtered_commands
        if message.key == "up" and matches:
            return replace(self, selected=max(0, self.selected - 1))
        if message.key == "down" and matches:
            return replace(self, selected=min(len(matches) - 1, self.selected + 1))
        if message.key == "pageup" and matches:
            return replace(self, selected=max(0, self.selected - self.max_visible))
        if message.key == "pagedown" and matches:
            return replace(self, selected=min(len(matches) - 1, self.selected + self.max_visible))
        if message.key == "enter":
            if self.state.editable and matches and matches[self.selected].enabled:
                chosen = matches[self.selected]
                return replace(
                    self,
                    last_command_id=chosen.id,
                    activations=self.activations + 1,
                    opened=False,
                )
            return self
        if not self.state.editable:
            return self
        bounds = _boundaries(self.query)
        previous = max((n for n in bounds if n < self.cursor), default=0)
        following = min((n for n in bounds if n > self.cursor), default=len(self.query))
        if message.key == "left":
            return replace(self, cursor=previous)
        if message.key == "right":
            return replace(self, cursor=following)
        if message.key == "home":
            return replace(self, cursor=0)
        if message.key == "end":
            return replace(self, cursor=len(self.query))
        if message.key == "backspace" and self.cursor:
            updated = self.query[:previous] + self.query[self.cursor :]
            return replace(self, query=updated, cursor=previous, selected=0, offset=0)
        if message.key == "delete" and self.cursor < len(self.query):
            updated = self.query[: self.cursor] + self.query[following:]
            return replace(self, query=updated, selected=0, offset=0)
        if message.text and not set(message.modifiers).intersection(("ctrl", "alt", "super", "meta")):
            inserted = message.text.replace("\r", "").replace("\n", "")
            if inserted:
                updated = self.query[: self.cursor] + inserted + self.query[self.cursor :]
                return replace(self, query=updated, cursor=self.cursor + len(inserted), selected=0, offset=0)
        return self

    def measure(self) -> Size:
        return text_size(self.view())

    def view(self) -> str:
        if self.width == 0:
            return ""
        suffix = _state_suffix(self.state)
        if not self.opened:
            return _clip("  [palette closed]" + suffix, self.width)
        text = self.query or self.placeholder
        if self.state.editable:
            shown = (self.query[: self.cursor] + "|" + self.query[self.cursor :]) if self.query else ("|" + self.placeholder)
        else:
            shown = text
        lines = [_clip("> " + shown + suffix, self.width)]
        matches = self.filtered_commands
        if not matches:
            lines.append(_clip("  (no matching commands)", self.width))
        else:
            window = matches[self.offset : self.offset + self.max_visible]
            for local_index, item in enumerate(window):
                index = self.offset + local_index
                marker = "> " if index == self.selected else "  "
                extras = []
                if item.shortcut:
                    extras.append(f"[{item.shortcut}]")
                if item.description:
                    extras.append(item.description)
                if not item.enabled:
                    extras.append("[disabled]")
                detail = (" — " + " ".join(extras)) if extras else ""
                lines.append(_clip(marker + item.label + detail, self.width))
        return "\n".join(lines)

    def accessibility(self) -> str:
        phase = "open" if self.opened else "closed"
        matches = self.filtered_commands
        current = self.selected_command
        summary = f"{current.label}{' (disabled)' if not current.enabled else ''}" if current else "no match"
        last = f", last {self.last_command_id}" if self.last_command_id else ""
        return f"{self.state.describe()} | {phase} | {len(matches)} matches | {summary}{last}"


@dataclass(frozen=True)
class TreeNode:
    id: str
    label: str
    children: tuple["TreeNode", ...] = ()
    enabled: bool = True

    def __post_init__(self) -> None:
        if type(self.id) is not str or not self.id or len(self.id) > 128:
            raise ValueError("TreeNode requires a bounded non-empty id")
        if type(self.label) is not str:
            raise TypeError("TreeNode label must be a string")
        if type(self.enabled) is not bool:
            raise TypeError("TreeNode enabled must be a boolean")
        if not isinstance(self.children, Sequence) or isinstance(self.children, (str, bytes)):
            raise TypeError("TreeNode children must be a sequence of TreeNode")
        normalized = tuple(self.children)
        if any(type(child) is not TreeNode for child in normalized):
            raise TypeError("TreeNode children must be TreeNode instances")
        object.__setattr__(self, "children", normalized)


@dataclass(frozen=True)
class Tree:
    roots: tuple[TreeNode, ...] = ()
    expanded: frozenset[str] = frozenset()
    selected_id: str | None = None
    height: int | None = None
    offset: int = 0
    width: int | None = None
    last_activated_id: str | None = None
    activations: int = 0
    state: ComponentState = ComponentState("tree", "Tree")

    def __post_init__(self) -> None:
        if not isinstance(self.roots, Sequence) or isinstance(self.roots, (str, bytes)):
            raise TypeError("Tree roots must be a sequence of TreeNode")
        normalized = tuple(self.roots)
        if any(type(node) is not TreeNode for node in normalized):
            raise TypeError("Tree roots must be TreeNode instances")
        seen: set[str] = set()

        def validate(nodes: tuple[TreeNode, ...], depth: int) -> None:
            if depth > 32:
                raise ValueError("Tree depth exceeds the 32-level limit")
            for node in nodes:
                if len(seen) >= 4096 or node.id in seen:
                    raise ValueError("Tree node ids must be unique within 4096 nodes")
                seen.add(node.id)
                validate(node.children, depth + 1)

        validate(normalized, 0)
        if not isinstance(self.expanded, (set, frozenset)):
            raise TypeError("Tree expanded ids must be a frozenset")
        if self.height is not None and (type(self.height) is not int or not 0 <= self.height <= 1024):
            raise ValueError("Tree height must be between 0 and 1024 rows")
        if type(self.offset) is not int or self.offset < 0:
            raise ValueError("Tree offset must be a nonnegative integer")
        if type(self.activations) is not int or self.activations < 0:
            raise ValueError("Tree activations must be a nonnegative integer")
        _validate_width(self.width, "Tree")
        object.__setattr__(self, "roots", normalized)
        object.__setattr__(self, "expanded", frozenset(self.expanded))
        visible = self.visible_nodes()
        ids = [entry[0].id for entry in visible]
        selected_id = self.selected_id if self.selected_id in ids else (ids[0] if ids else None)
        object.__setattr__(self, "selected_id", selected_id)
        if visible and self.height is not None and self.height > 0:
            index = ids.index(selected_id)
            max_offset = max(0, len(visible) - self.height)
            offset = max(min(self.offset, index), index - self.height + 1)
            offset = max(0, min(offset, max_offset))
        else:
            offset = 0
        object.__setattr__(self, "offset", offset)

    def visible_nodes(self) -> tuple[tuple[TreeNode, int, str | None], ...]:
        result: list[tuple[TreeNode, int, str | None]] = []

        def walk(nodes: tuple[TreeNode, ...], depth: int, parent_id: str | None) -> None:
            for node in nodes:
                result.append((node, depth, parent_id))
                if node.children and node.id in self.expanded:
                    walk(node.children, depth + 1, node.id)

        walk(self.roots, 0, None)
        return tuple(result)

    def update(self, message: Msg) -> "Tree":
        if (
            not self.state.focused
            or self.state.disabled
            or not isinstance(message, KeyMsg)
            or message.action == "release"
        ):
            return self
        visible = self.visible_nodes()
        if not visible:
            return self
        ids = [entry[0].id for entry in visible]
        index = ids.index(self.selected_id)
        node, _depth, parent_id = visible[index]
        step = max(1, self.height) if self.height is not None else 5
        if message.key in ("up", "k"):
            return replace(self, selected_id=ids[max(0, index - 1)])
        if message.key in ("down", "j"):
            return replace(self, selected_id=ids[min(len(ids) - 1, index + 1)])
        if message.key == "pageup":
            return replace(self, selected_id=ids[max(0, index - step)])
        if message.key == "pagedown":
            return replace(self, selected_id=ids[min(len(ids) - 1, index + step)])
        if message.key == "home":
            return replace(self, selected_id=ids[0])
        if message.key == "end":
            return replace(self, selected_id=ids[-1])
        if message.key in ("right", "l"):
            if node.children:
                if node.id not in self.expanded:
                    return replace(self, expanded=self.expanded | {node.id})
                return replace(self, selected_id=node.children[0].id)
            return self
        if message.key in ("left", "h"):
            if node.children and node.id in self.expanded:
                return replace(self, expanded=self.expanded - {node.id})
            if parent_id is not None:
                return replace(self, selected_id=parent_id)
            return self
        if message.key in ("space", " ") and self.state.editable and node.children:
            toggled = (self.expanded - {node.id}) if node.id in self.expanded else (self.expanded | {node.id})
            return replace(self, expanded=toggled)
        if message.key in ("enter", "space", " ") and self.state.editable and node.enabled:
            return replace(self, last_activated_id=node.id, activations=self.activations + 1)
        return self

    def measure(self) -> Size:
        return text_size(self.view())

    def view(self) -> str:
        if self.width == 0 or self.height == 0:
            return ""
        visible = self.visible_nodes()
        suffix = _state_suffix(self.state)
        if not visible:
            return _clip("  (empty)" + suffix, self.width)
        window = visible[self.offset : self.offset + self.height] if self.height is not None else visible
        show_cursor = self.state.focused and not self.state.disabled
        lines = []
        for idx, (node, depth, _parent_id) in enumerate(window):
            pointer = "> " if show_cursor and node.id == self.selected_id else "  "
            if node.children:
                glyph = "v " if node.id in self.expanded else "> "
            else:
                glyph = "- "
            disabled = " [disabled]" if not node.enabled else ""
            line = pointer + ("  " * depth) + glyph + node.label + disabled + (suffix if idx == 0 else "")
            lines.append(_clip(line, self.width))
        return "\n".join(lines)

    def accessibility(self) -> str:
        visible = self.visible_nodes()
        if not visible:
            return f"{self.state.describe()}: empty"
        node, depth, _parent_id = next(entry for entry in visible if entry[0].id == self.selected_id)
        kind = ("expanded" if node.id in self.expanded else "collapsed") if node.children else "leaf"
        disabled = ", disabled" if not node.enabled else ""
        return f"{self.state.describe()} | {node.label} ({kind}, depth {depth}{disabled}) | {len(visible)} visible"


@dataclass(frozen=True)
class TabItem:
    id: str
    label: str
    disabled: bool = False

    def __post_init__(self) -> None:
        if type(self.id) is not str or not self.id or len(self.id) > 128:
            raise ValueError("TabItem requires a bounded non-empty id")
        if type(self.label) is not str or not self.label:
            raise ValueError("TabItem requires a non-empty label")
        if type(self.disabled) is not bool:
            raise TypeError("TabItem disabled must be a boolean")


@dataclass(frozen=True)
class Tabs:
    items: tuple[TabItem, ...] = ()
    active: int = 0
    width: int | None = None
    state: ComponentState = ComponentState("tabs", "Tabs")

    def __post_init__(self) -> None:
        if not isinstance(self.items, Sequence) or isinstance(self.items, (str, bytes)):
            raise TypeError("Tabs items must be a sequence of TabItem")
        normalized = tuple(self.items)
        if len(normalized) > 64 or any(type(item) is not TabItem for item in normalized):
            raise ValueError("Tabs requires up to 64 TabItem values")
        if len({item.id for item in normalized}) != len(normalized):
            raise ValueError("Tabs item ids must be unique")
        if type(self.active) is not int:
            raise TypeError("Tabs active index must be an integer")
        _validate_width(self.width, "Tabs")
        if normalized:
            active = max(0, min(self.active, len(normalized) - 1))
            if normalized[active].disabled:
                enabled_indices = [i for i, item in enumerate(normalized) if not item.disabled]
                if enabled_indices:
                    active = enabled_indices[0]
        else:
            active = 0
        object.__setattr__(self, "items", normalized)
        object.__setattr__(self, "active", active)

    @property
    def active_tab(self) -> TabItem | None:
        return self.items[self.active] if self.items else None

    def _move(self, step: int) -> int:
        enabled = [i for i, item in enumerate(self.items) if not item.disabled]
        if not enabled:
            return self.active
        if step == -2:
            return enabled[0]
        if step == 2:
            return enabled[-1]
        pos = enabled.index(self.active) if self.active in enabled else 0
        return enabled[max(0, min(pos + step, len(enabled) - 1))]

    def update(self, message: Msg) -> "Tabs":
        if (
            not self.state.focused
            or self.state.disabled
            or not self.items
            or not isinstance(message, KeyMsg)
            or message.action == "release"
        ):
            return self
        if message.key in ("left", "h"):
            target = self._move(-1)
        elif message.key in ("right", "l"):
            target = self._move(1)
        elif message.key == "home":
            target = self._move(-2)
        elif message.key == "end":
            target = self._move(2)
        else:
            return self
        return replace(self, active=target) if target != self.active else self

    def measure(self) -> Size:
        return text_size(self.view())

    def view(self) -> str:
        if self.width == 0:
            return ""
        marker = "> " if self.state.focused and not self.state.disabled else "  "
        suffix = _state_suffix(self.state)
        if not self.items:
            return _clip(marker + "(no tabs)" + suffix, self.width)
        rendered = []
        for index, item in enumerate(self.items):
            if index == self.active:
                rendered.append(f"[{item.label}]")
            elif item.disabled:
                rendered.append(f"{item.label} [disabled]")
            else:
                rendered.append(item.label)
        full = marker + " | ".join(rendered) + suffix
        if self.width is None or visual_width(full) <= self.width:
            return full
        active_part = rendered[self.active]
        start = self.active
        end = self.active + 1
        while True:
            candidate = marker + " | ".join(rendered[start:end]) + suffix
            if visual_width(candidate) > self.width:
                if start < self.active:
                    start += 1
                elif end > self.active + 1:
                    end -= 1
                break
            grew = False
            if start > 0:
                trial = marker + " | ".join(rendered[start - 1 : end]) + suffix
                if visual_width(trial) <= self.width:
                    start -= 1
                    grew = True
            if end < len(rendered):
                trial = marker + " | ".join(rendered[start : end + 1]) + suffix
                if visual_width(trial) <= self.width:
                    end += 1
                    grew = True
            if not grew:
                break
        slice_text = marker + " | ".join(rendered[start:end]) + suffix
        return clip_text(slice_text if visual_width(active_part) + visual_width(marker) <= self.width else active_part, self.width)

    def accessibility(self) -> str:
        current = self.active_tab
        if current is None:
            return f"{self.state.describe()}: empty"
        disabled = ", disabled" if current.disabled else ""
        return f"{self.state.describe()} | {current.label} ({self.active + 1} of {len(self.items)}{disabled})"

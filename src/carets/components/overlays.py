"""Immutable dialog and notification controls compatible with AppShell and FocusManager."""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Sequence

from ..layout import Size
from ..runtime import KeyMsg, Msg
from ..shell import Theme
from ..unicode import cell_width, clip_text, graphemes, visual_width
from .base import ComponentState, activated, text_size

_SEVERITY_PREFIX = {
    "info": "[INFO]",
    "success": "[OK]",
    "warning": "[WARN]",
    "error": "[ERROR]",
}

_SEVERITY_ROLE = {
    "info": "accent",
    "success": "success",
    "warning": "warning",
    "error": "error",
}


def _state_suffix(state: ComponentState) -> str:
    return " [disabled]" if state.disabled else " [read only]" if state.read_only else ""


def _wrap_plain(text: str, width: int) -> list[str]:
    if width <= 0:
        return []
    lines: list[str] = []
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    for paragraph in normalized.split("\n"):
        if not paragraph:
            lines.append("")
            continue
        current: list[str] = []
        used = 0
        for cluster in graphemes(paragraph):
            size = cell_width(cluster)
            if used + size > width:
                if size > width:
                    continue
                lines.append("".join(current))
                current = [cluster]
                used = size
            else:
                current.append(cluster)
                used += size
        lines.append("".join(current))
    return lines


@dataclass(frozen=True)
class Dialog:
    title: str
    body: str = ""
    actions: tuple[str, ...] = ("Cancel", "Confirm")
    selected_action: int = 0
    opened: bool = True
    result: str | None = None
    width: int = 40
    height: int | None = None
    theme: Theme = Theme()
    state: ComponentState = ComponentState("dialog", "Dialog")

    def __post_init__(self) -> None:
        if type(self.title) is not str or type(self.body) is not str:
            raise TypeError("Dialog title and body must be strings")
        if not isinstance(self.actions, Sequence) or isinstance(self.actions, (str, bytes)):
            raise TypeError("Dialog actions must be a sequence of strings")
        normalized = tuple(self.actions)
        if not 1 <= len(normalized) <= 8 or any(type(a) is not str or not a for a in normalized):
            raise ValueError("Dialog requires 1 to 8 non-empty action labels")
        if type(self.selected_action) is not int:
            raise TypeError("Dialog selected_action must be an integer")
        if type(self.opened) is not bool:
            raise TypeError("Dialog opened flag must be a boolean")
        if self.result is not None and type(self.result) is not str:
            raise TypeError("Dialog result must be a string or None")
        if type(self.width) is not int or not 0 <= self.width <= 4096:
            raise ValueError("Dialog width must be between 0 and 4096 cells")
        if self.height is not None and (type(self.height) is not int or not 0 <= self.height <= 1024):
            raise ValueError("Dialog height must be between 0 and 1024 rows")
        if type(self.theme) is not Theme:
            raise TypeError("Dialog theme must be a Theme")
        object.__setattr__(self, "actions", normalized)
        object.__setattr__(self, "selected_action", max(0, min(self.selected_action, len(normalized) - 1)))

    def update(self, message: Msg) -> "Dialog":
        if (
            not self.opened
            or not self.state.focused
            or self.state.disabled
            or not isinstance(message, KeyMsg)
            or message.action == "release"
        ):
            return self
        if message.key in ("left", "h"):
            return replace(self, selected_action=max(0, self.selected_action - 1))
        if message.key in ("right", "l"):
            return replace(self, selected_action=min(len(self.actions) - 1, self.selected_action + 1))
        if message.key == "home":
            return replace(self, selected_action=0)
        if message.key == "end":
            return replace(self, selected_action=len(self.actions) - 1)
        if self.state.editable and message.key == "escape":
            return replace(self, opened=False, result="dismiss")
        if self.state.editable and activated(message):
            return replace(self, opened=False, result=self.actions[self.selected_action])
        return self

    def measure(self) -> Size:
        if not self.opened or self.width == 0 or self.height == 0:
            return Size(0, 0)
        return text_size(self.view())

    def view(self) -> str:
        if not self.opened or self.width == 0 or self.height == 0:
            return ""
        suffix = _state_suffix(self.state)
        action_tokens = []
        show_focus = self.state.focused and not self.state.disabled
        for index, label in enumerate(self.actions):
            if show_focus and index == self.selected_action:
                action_tokens.append(f"[> {label} <]")
            elif index == self.selected_action:
                action_tokens.append(f"[* {label} *]")
            else:
                action_tokens.append(f"[ {label} ]")
        action_line = " ".join(action_tokens)
        if self.width < 4 or (self.height is not None and self.height < 3):
            compact = [clip_text("[dialog] " + self.title + suffix, self.width)]
            if self.body:
                compact.extend(_wrap_plain(self.body, self.width))
            compact.append(clip_text(action_line, self.width))
            if self.height is not None:
                compact = compact[: self.height]
            return "\n".join(compact)
        inner = self.width - 4
        header = clip_text(self.title + suffix, inner)
        body_lines = _wrap_plain(self.body, inner) if self.body else []
        if self.height is not None:
            room = max(0, self.height - 4)
            body_lines = body_lines[:room]
        content = [header] + body_lines + [clip_text(action_line, inner)]
        border = "─" * (self.width - 2)
        rows = [f"┌{border}┐"]
        for line in content:
            clipped = clip_text(line, inner)
            pad = max(0, inner - visual_width(clipped))
            rows.append(f"│ {clipped}{' ' * pad} │")
        rows.append(f"└{border}┘")
        if self.height is not None and len(rows) > self.height:
            rows = rows[: self.height - 1] + [rows[-1]] if self.height > 1 else rows[:1]
        return "\n".join(rows)

    def accessibility(self) -> str:
        phase = "open" if self.opened else "closed"
        outcome = f", result {self.result}" if self.result is not None else ""
        current = self.actions[self.selected_action]
        return f"{self.state.describe()} | {phase} | {self.title} | action {current}{outcome}"


@dataclass(frozen=True)
class Notification:
    message: str
    severity: str = "info"
    title: str = ""
    dismissible: bool = True
    dismissed: bool = False
    width: int | None = None
    theme: Theme = Theme()
    state: ComponentState = ComponentState("notification", "Notification")

    def __post_init__(self) -> None:
        if type(self.message) is not str or type(self.title) is not str:
            raise TypeError("Notification title and message must be strings")
        if self.severity not in _SEVERITY_PREFIX:
            raise ValueError("Notification severity must be info, success, warning, or error")
        if type(self.dismissible) is not bool or type(self.dismissed) is not bool:
            raise TypeError("Notification flags must be booleans")
        if self.width is not None and (type(self.width) is not int or not 0 <= self.width <= 4096):
            raise ValueError("Notification width must be between 0 and 4096 cells")
        if type(self.theme) is not Theme:
            raise TypeError("Notification theme must be a Theme")

    @property
    def theme_role(self) -> str:
        return _SEVERITY_ROLE[self.severity]

    def update(self, message: Msg) -> "Notification":
        if (
            self.dismissed
            or not self.dismissible
            or not self.state.editable
            or not isinstance(message, KeyMsg)
            or message.action == "release"
        ):
            return self
        if message.key == "escape" or activated(message):
            return replace(self, dismissed=True)
        return self

    def measure(self) -> Size:
        if self.dismissed or self.width == 0:
            return Size(0, 0)
        return text_size(self.view())

    def view(self) -> str:
        if self.dismissed or self.width == 0:
            return ""
        marker = "> " if self.state.focused and not self.state.disabled else "  "
        prefix = _SEVERITY_PREFIX[self.severity]
        head = f"{prefix} {self.title}" if self.title else prefix
        dismiss_hint = " [dismiss]" if self.dismissible else ""
        suffix = _state_suffix(self.state)
        raw = f"{marker}{head}: {self.message}{dismiss_hint}{suffix}" if self.message else f"{marker}{head}{dismiss_hint}{suffix}"
        if self.width is None:
            return raw
        return "\n".join(_wrap_plain(raw, self.width))

    def accessibility(self) -> str:
        phase = "dismissed" if self.dismissed else "active"
        heading = f"{self.title}: " if self.title else ""
        return f"{self.state.describe()} | {self.severity} | {phase} | {heading}{self.message}"

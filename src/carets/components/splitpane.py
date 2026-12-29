"""Immutable interactive split-pane control built over layout primitives."""
from __future__ import annotations

from dataclasses import dataclass, is_dataclass, replace
import math

from ..layout import Column, LayoutResult, Leaf, Row, Size, fixed
from ..renderer import ScreenBuffer
from ..runtime import KeyMsg, MouseMsg, Msg
from .base import Component, ComponentState


def _child_state(child: Component) -> ComponentState | None:
    state = getattr(child, "state", None)
    return state if isinstance(state, ComponentState) else None


def _bind_child(child: Component, *, focused: bool, disabled: bool, read_only: bool) -> Component:
    state = _child_state(child)
    if state is None or not is_dataclass(child):
        return child
    return replace(
        child,
        state=replace(
            state,
            focused=focused,
            disabled=state.disabled or disabled,
            read_only=state.read_only or read_only,
        ),
    )


def _restore_state(updated: Component, original: ComponentState | None) -> Component:
    if original is None or not is_dataclass(updated):
        return updated
    return replace(updated, state=original)


@dataclass(frozen=True)
class SplitPane:
    first: Component
    second: Component
    width: int = 80
    height: int = 24
    ratio: float = 0.5
    step: float = 0.1
    min_first: int = 1
    min_second: int = 1
    vertical: bool = False
    active_pane: int = 0
    divider_focused: bool = False
    state: ComponentState = ComponentState("split_pane", "Split pane")

    def __post_init__(self) -> None:
        if not isinstance(self.first, Component) or not isinstance(self.second, Component):
            raise TypeError("SplitPane children must satisfy the Component protocol")
        if type(self.width) is not int or not 0 <= self.width <= 4096:
            raise ValueError("SplitPane width must be between 0 and 4096 cells")
        if type(self.height) is not int or not 0 <= self.height <= 1024:
            raise ValueError("SplitPane height must be between 0 and 1024 rows")
        if type(self.ratio) not in (int, float) or not math.isfinite(self.ratio) or not 0.0 <= self.ratio <= 1.0:
            raise ValueError("SplitPane ratio must be finite and between 0.0 and 1.0")
        if type(self.step) not in (int, float) or not math.isfinite(self.step) or not 0.0 < self.step <= 0.5:
            raise ValueError("SplitPane step must be finite and in (0.0, 0.5]")
        if any(type(v) is not int or v < 0 for v in (self.min_first, self.min_second)):
            raise ValueError("SplitPane minimum sizes must be nonnegative integers")
        if type(self.vertical) is not bool or type(self.divider_focused) is not bool:
            raise TypeError("SplitPane flags must be booleans")
        if self.active_pane not in (0, 1):
            raise ValueError("SplitPane active_pane must be 0 or 1")

    def _bounds_ratio(self) -> tuple[float, float]:
        main = self.height if self.vertical else self.width
        available = max(0, main - 1)
        if available <= 0:
            return (0.0, 1.0)
        if self.min_first + self.min_second <= available:
            return (self.min_first / available, (available - self.min_second) / available)
        return (0.0, 1.0)

    def layout(self) -> LayoutResult:
        main = self.height if self.vertical else self.width
        container = Column if self.vertical else Row
        axis = "height" if self.vertical else "width"
        if main <= 1:
            first_size = main
            divider_size = 0
            second_size = 0
        else:
            divider_size = 1
            available = main - 1
            raw = round(available * self.ratio)
            if self.min_first + self.min_second <= available:
                first_size = max(self.min_first, min(raw, available - self.min_second))
            else:
                first_size = max(0, min(raw, available))
            second_size = available - first_size
        tree = container(
            "split",
            Leaf("first", **{axis: fixed(first_size)}),
            Leaf("divider", **{axis: fixed(divider_size)}),
            Leaf("second", **{axis: fixed(second_size)}),
        )
        return tree.arrange(self.width, self.height)

    def update(self, message: Msg) -> "SplitPane":
        if not self.state.focused or self.state.disabled:
            return self
        if isinstance(message, MouseMsg):
            if message.action == "press":
                target = self.layout().hit(message.x, message.y)
                if target == "first":
                    return replace(self, active_pane=0, divider_focused=False)
                if target == "second":
                    return replace(self, active_pane=1, divider_focused=False)
                if target == "divider":
                    return replace(self, divider_focused=True)
            elif message.action in ("drag", "motion") and self.divider_focused and self.state.editable:
                main = self.height if self.vertical else self.width
                available = max(1, main - 1)
                pos = message.y if self.vertical else message.x
                low, high = self._bounds_ratio()
                ratio = max(low, min(high, pos / available))
                return replace(self, ratio=ratio)
            return self
        if not isinstance(message, KeyMsg) or message.action == "release":
            return self
        if message.key in ("tab", "shift-tab", "backtab"):
            reverse = message.key != "tab" or "shift" in message.modifiers
            order = ((0, False), (0, True), (1, False))
            current = (0, True) if self.divider_focused else (self.active_pane, False)
            index = order.index(current)
            next_pane, next_divider = order[(index + (-1 if reverse else 1)) % len(order)]
            return replace(self, active_pane=next_pane, divider_focused=next_divider)
        if self.divider_focused:
            if not self.state.editable:
                return self
            low, high = self._bounds_ratio()
            dec_keys = ("up", "k") if self.vertical else ("left", "h")
            inc_keys = ("down", "j") if self.vertical else ("right", "l")
            if message.key in dec_keys:
                return replace(self, ratio=max(low, min(high, self.ratio - self.step)))
            if message.key in inc_keys:
                return replace(self, ratio=max(low, min(high, self.ratio + self.step)))
            if message.key == "home":
                return replace(self, ratio=low)
            if message.key == "end":
                return replace(self, ratio=high)
            return self
        if self.active_pane == 0:
            original = _child_state(self.first)
            bound = _bind_child(self.first, focused=True, disabled=False, read_only=self.state.read_only)
            updated = _restore_state(bound.update(message), original)
            return replace(self, first=updated)
        original = _child_state(self.second)
        bound = _bind_child(self.second, focused=True, disabled=False, read_only=self.state.read_only)
        updated = _restore_state(bound.update(message), original)
        return replace(self, second=updated)

    def measure(self) -> Size:
        return Size(self.width, self.height)

    def view(self) -> str:
        if self.width == 0 or self.height == 0:
            return ""
        arranged = self.layout()
        buffer = ScreenBuffer(self.width, self.height)
        first_bound = _bind_child(
            self.first,
            focused=self.state.focused and not self.state.disabled and not self.divider_focused and self.active_pane == 0,
            disabled=self.state.disabled,
            read_only=self.state.read_only,
        )
        second_bound = _bind_child(
            self.second,
            focused=self.state.focused and not self.state.disabled and not self.divider_focused and self.active_pane == 1,
            disabled=self.state.disabled,
            read_only=self.state.read_only,
        )
        first_region = arranged.get("first").clip
        for row, line in enumerate(first_bound.view().splitlines()):
            if row >= first_region.height:
                break
            buffer.write(first_region.x, first_region.y + row, line, clip=first_region)
        divider_region = arranged.get("divider").clip
        if divider_region.width and divider_region.height:
            glyph = ("━" if self.divider_focused else "─") if self.vertical else ("┃" if self.divider_focused else "│")
            for row in range(divider_region.height):
                buffer.write(divider_region.x, divider_region.y + row, glyph * divider_region.width, clip=divider_region)
        second_region = arranged.get("second").clip
        for row, line in enumerate(second_bound.view().splitlines()):
            if row >= second_region.height:
                break
            buffer.write(second_region.x, second_region.y + row, line, clip=second_region)
        return buffer.to_text()

    def accessibility(self) -> str:
        orientation = "vertical" if self.vertical else "horizontal"
        focus_label = "divider" if self.divider_focused else ("first" if self.active_pane == 0 else "second")
        active = self.first if self.active_pane == 0 else self.second
        detail = active.accessibility() if not self.divider_focused else f"split {round(self.ratio * 100)}%"
        return f"{self.state.describe()} | {orientation} | {round(self.ratio * 100)}% | {focus_label} | {detail}"

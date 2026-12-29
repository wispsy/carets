"""Showcase composing the core widget library inside one AppShell and Program."""
from __future__ import annotations

import asyncio
from dataclasses import replace

from carets import AppShell, FocusManager, KeyMsg, Program, ShellCommand, Theme, WindowSizeMsg
from carets.components import (
    Button,
    Checkbox,
    CommandItem,
    CommandPalette,
    ComponentState,
    Dialog,
    FileEntry,
    FilePicker,
    Label,
    Notification,
    Progress,
    RadioGroup,
    RichText,
    SelectMenu,
    SplitPane,
    TabItem,
    Tabs,
    TextArea,
    TextSpan,
    Tree,
    TreeNode,
)


class WidgetShowcase:
    def __init__(self) -> None:
        self.width, self.height = 80, 24
        self.theme = Theme()
        self.shell = AppShell("Widget library", theme=self.theme)
        self.focus = FocusManager()
        self.focus.register("workspace")
        self.focus.add_scope("dialog")
        self.focus.register("confirm", scope="dialog")

        self.tabs = Tabs(
            (
                TabItem("overview", "Overview"),
                TabItem("pickers", "Pickers"),
                TabItem("workspace", "Workspace"),
                TabItem("overlays", "Overlays"),
            ),
            state=ComponentState("tabs", "Sections", focused=True),
        )
        self.summary = RichText(
            (
                TextSpan("Carets ", "accent"),
                TextSpan("widget library showcase ", "text"),
                TextSpan("(ready)", "success"),
            ),
            theme=self.theme,
            state=ComponentState("summary", "Summary", read_only=True),
        )
        self.save_button = Button("Save", ComponentState("save", "Save"))
        self.auto_check = Checkbox("Auto-save", checked=True, state=ComponentState("auto", "Auto-save"))
        self.progress = Progress(0.75, state=ComponentState("progress", "Progress"))
        self.radio = RadioGroup(("Compact", "Standard", "Expanded"), selected=1, state=ComponentState("density", "Density"))
        self.menu = SelectMenu(("Python", "Markdown", "TOML", "JSON"), state=ComponentState("format", "Format"))
        self.palette = CommandPalette(
            (
                CommandItem("save", "Save document", "Write buffer", "Ctrl+S"),
                CommandItem("dialog", "Open dialog", "Show modal confirmation", "d"),
                CommandItem("notify", "Reset notice", "Restore status banner"),
            ),
            state=ComponentState("palette", "Palette"),
        )
        self.tree = Tree(
            (
                TreeNode("src", "src", (TreeNode("components", "components"), TreeNode("layout", "layout.py"))),
                TreeNode("docs", "docs", (TreeNode("guide", "components.md"),)),
            ),
            expanded=frozenset({"src"}),
            state=ComponentState("tree", "Project tree"),
        )
        self.files = FilePicker(
            "/project",
            (
                FileEntry("docs", "/project/docs", is_dir=True),
                FileEntry("README.md", "/project/README.md", size=3400),
                FileEntry("pyproject.toml", "/project/pyproject.toml", size=820),
            ),
            state=ComponentState("files", "Files"),
        )
        self.editor = TextArea("Line 1\nLine 2", placeholder="Notes...", state=ComponentState("editor", "Notes"))
        self.split = SplitPane(self.tree, self.editor, width=76, height=16, ratio=0.4, state=ComponentState("split", "Split"))
        self.notification = Notification("All widgets loaded", severity="success", title="Ready", state=ComponentState("notice", "Notice"))
        self.dialog = Dialog("Apply changes?", "Update the preview configuration.", ("Cancel", "Apply"), state=ComponentState("confirm", "Confirm"))
        self.dialog_open = False
        self.status = "Tab switches sections | d opens dialog"

    def _active_body(self) -> str:
        active = self.tabs.active_tab
        body_width = max(1, self.width - (22 if self.width >= self.shell.narrow_width else 0))
        body_height = max(1, self.height - 2)
        if active is None:
            return ""
        if active.id == "overview":
            lines = [
                replace(self.tabs, width=body_width).view(),
                replace(self.summary, width=body_width).view(),
                self.save_button.view(),
                self.auto_check.view(),
                self.progress.view(),
                replace(self.notification, width=body_width).view(),
            ]
            return "\n".join(line for line in lines if line)
        if active.id == "pickers":
            return "\n".join((
                replace(self.tabs, width=body_width).view(),
                replace(self.radio, width=body_width).view(),
                replace(self.menu, width=body_width).view(),
                replace(self.files, width=body_width, height=max(1, min(6, body_height - 4))).view(),
            ))
        if active.id == "workspace":
            pane_height = max(1, body_height - 2)
            return "\n".join((
                replace(self.tabs, width=body_width).view(),
                replace(self.split, width=body_width, height=pane_height).view(),
            ))
        return "\n".join((
            replace(self.tabs, width=body_width).view(),
            replace(self.palette, width=body_width).view(),
            replace(Label("Press d to open the modal dialog."), state=ComponentState("hint")).view(),
        ))

    def update(self, message) -> None:
        if isinstance(message, WindowSizeMsg):
            self.width, self.height = message.width, message.height
            return
        if not isinstance(message, KeyMsg):
            return
        if self.dialog_open:
            focused_dialog = replace(self.dialog, state=replace(self.dialog.state, focused=True))
            updated = focused_dialog.update(message)
            self.dialog = updated
            if not updated.opened:
                self.dialog_open = False
                self.focus.dismiss()
                self.status = f"Dialog result: {updated.result}"
            return
        if message.key == "tab":
            self.tabs = self.tabs.update(KeyMsg("right"))
            return
        if message.key == "d" and message.action == "press":
            self.dialog = replace(self.dialog, opened=True, result=None)
            self.dialog_open = True
            self.focus.activate("dialog", modal=True)
            return
        active = self.tabs.active_tab
        if active is not None and active.id == "workspace":
            self.split = replace(self.split, state=replace(self.split.state, focused=True)).update(message)
        elif active is not None and active.id == "pickers":
            self.radio = replace(self.radio, state=replace(self.radio.state, focused=True)).update(message)
        elif active is not None and active.id == "overlays":
            self.palette = replace(self.palette, state=replace(self.palette.state, focused=True)).update(message)
        else:
            self.notification = replace(self.notification, state=replace(self.notification.state, focused=True)).update(message)

    def view(self):
        modal = replace(self.dialog, width=max(1, min(48, self.width))).view() if self.dialog_open else None
        return self.shell.frame(
            self.width,
            self.height,
            body=self._active_body(),
            navigation=("Overview", "Pickers", "Workspace", "Overlays"),
            selected=self.tabs.active,
            status=self.status,
            commands=(
                ShellCommand("tab", "Tab", "section"),
                ShellCommand("dialog", "d", "dialog"),
            ),
            modal=modal,
        ).buffer


if __name__ == "__main__":
    asyncio.run(Program(WidgetShowcase()).run())

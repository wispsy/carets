"""Cross-widget contract conformance and showcase integration tests."""
from dataclasses import replace
import importlib.util
from pathlib import Path
import unittest

from carets import KeyMsg, Size
from carets.components import (
    Button,
    Checkbox,
    CommandItem,
    CommandPalette,
    Component,
    ComponentAdapter,
    ComponentState,
    Dialog,
    FileEntry,
    FilePicker,
    Label,
    ListModel,
    Notification,
    Progress,
    RadioGroup,
    RichText,
    SelectMenu,
    Spinner,
    SplitPane,
    TabItem,
    Tabs,
    TextArea,
    TextInput,
    TextSpan,
    Tree,
    TreeNode,
    Viewport,
)
from carets.testing import TestProgram


def _all_widgets(state):
    return (
        Label("Hello 界", state=state),
        Button("Save", state=state),
        Checkbox("Enabled", state=state),
        Progress(0.5, state=state),
        ComponentAdapter(TextInput("abc"), state),
        ComponentAdapter(ListModel(("one", "two")), state),
        ComponentAdapter(Viewport("a\nb\nc", width=10, height=2), state),
        ComponentAdapter(Spinner(), state),
        RichText((TextSpan("Hello 界", "accent"),), width=20, height=2, state=state),
        RadioGroup(("A", "B"), state=state),
        SelectMenu(("A", "B"), state=state),
        CommandPalette((CommandItem("run", "Run"),), state=state),
        Tree((TreeNode("root", "Root", (TreeNode("leaf", "Leaf"),)),), state=state),
        Tabs((TabItem("one", "One"), TabItem("two", "Two")), state=state),
        Dialog("Title", "Body", width=20, state=state),
        Notification("Message", state=state),
        TextArea("Hello\nWorld", width=20, height=4, state=state),
        FilePicker("/tmp", (FileEntry("a.txt", "/tmp/a.txt", size=12),), width=20, height=4, state=state),
        SplitPane(Label("Left"), Label("Right"), width=20, height=4, state=state),
    )


class WidgetContractTests(unittest.IsolatedAsyncioTestCase):
    def test_all_components_honor_shared_contracts(self):
        focused = ComponentState("ctrl", "Control", focused=True)
        for widget in _all_widgets(focused):
            with self.subTest(widget=type(widget).__name__):
                self.assertIsInstance(widget, Component)
                measured = widget.measure()
                self.assertIsInstance(measured, Size)
                self.assertIsInstance(widget.view(), str)
                description = widget.accessibility()
                self.assertIn("Control", description)
                # Key release never changes component state.
                self.assertEqual(widget.update(KeyMsg("enter", action="release")), widget)
                # Disabled components refuse interaction and expose disabled state.
                disabled = replace(widget, state=replace(focused, disabled=True))
                self.assertEqual(disabled.update(KeyMsg("down")), disabled)
                self.assertEqual(disabled.update(KeyMsg("enter")), disabled)
                self.assertIn("disabled", disabled.accessibility())
                # Unfocused components ignore input (except Spinner animation frames).
                unfocused = replace(widget, state=replace(focused, focused=False))
                if not (isinstance(widget, ComponentAdapter) and isinstance(widget.model, Spinner)):
                    self.assertEqual(unfocused.update(KeyMsg("down")), unfocused)
                    self.assertEqual(unfocused.update(KeyMsg("enter")), unfocused)

    async def test_widget_showcase_runs_and_resizes_in_one_program(self):
        path = Path(__file__).resolve().parents[1] / "examples" / "widgets.py"
        spec = importlib.util.spec_from_file_location("widgets", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        async with TestProgram(module.WidgetShowcase()) as app:
            for width, height in ((18, 6), (60, 18), (100, 30)):
                await app.resize(width, height)
                app.assert_fits(width, height)
            for _ in range(4):
                await app.send(KeyMsg("tab"))
                app.assert_fits(100, 30)
            await app.send(KeyMsg("d", "d"))
            self.assertTrue(app.model.dialog_open)
            app.assert_fits(100, 30)
            await app.send(KeyMsg("enter"))
            self.assertFalse(app.model.dialog_open)
            self.assertIn("Dialog result:", app.model.status)
        self.assertEqual(app.terminal.restore_count, 1)

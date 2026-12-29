from dataclasses import replace
import unittest

from carets import KeyMsg, MouseMsg
from carets.components import Button, Component, ComponentState, Label, SplitPane, TextArea
from carets.unicode import visual_width


class SplitPaneTests(unittest.TestCase):
    def test_focus_cycle_resize_routing_mouse_and_bounds(self):
        left = Button("Run", ComponentState("run"))
        right = TextArea("hello 界", width=10, height=4, state=ComponentState("notes"))
        state = ComponentState("split", "Workspace", focused=True)
        pane = SplitPane(left, right, width=21, height=4, ratio=0.5, step=0.1, state=state)
        self.assertIsInstance(pane, Component)
        # Active left pane receives activation.
        activated = pane.update(KeyMsg("enter"))
        self.assertEqual(activated.first.activations, 1)
        self.assertEqual(pane.first.activations, 0)
        # Tab moves to divider; right grows left pane.
        divider = activated.update(KeyMsg("tab"))
        self.assertTrue(divider.divider_focused)
        self.assertIn("┃", divider.view())
        grown = divider.update(KeyMsg("right"))
        self.assertGreater(grown.ratio, pane.ratio)
        # Tab moves to right pane and forwards text editing.
        focused_right = grown.update(KeyMsg("tab"))
        self.assertEqual((focused_right.active_pane, focused_right.divider_focused), (1, False))
        edited = focused_right.update(KeyMsg("x", "x"))
        self.assertTrue(edited.second.value.startswith("x"))
        # Read-only blocks divider resize and child edits while keeping focus cycling.
        readonly = replace(divider, state=replace(state, read_only=True))
        self.assertEqual(readonly.update(KeyMsg("right")).ratio, divider.ratio)
        self.assertEqual(readonly.update(KeyMsg("tab")).update(KeyMsg("x", "x")).second.value, right.value)
        # Vertical split and mouse focus/drag.
        vertical = replace(pane, vertical=True, width=10, height=7)
        self.assertIn("─", vertical.view())
        div_rect = vertical.layout().get("divider").clip
        dragged = vertical.update(MouseMsg(0, div_rect.y, action="press")).update(MouseMsg(0, 5, action="drag"))
        self.assertTrue(dragged.divider_focused)
        self.assertGreater(dragged.ratio, vertical.ratio)
        # Narrow/zero viewports remain bounded without exceptions.
        for width, height in ((0, 0), (1, 1), (2, 1), (5, 2), (21, 4)):
            resized = replace(SplitPane(Label("界界界界"), Label("abc"), width=width, height=height, state=state))
            lines = resized.view().splitlines()
            self.assertLessEqual(len(lines), height)
            self.assertTrue(all(visual_width(line) <= width for line in lines))
        self.assertIn("horizontal", pane.accessibility())

from dataclasses import replace
import unittest

from carets import KeyMsg
from carets.components import (
    CommandItem,
    CommandPalette,
    Component,
    ComponentState,
    TabItem,
    Tabs,
    Tree,
    TreeNode,
)
from carets.unicode import visual_width


class NavigationWidgetTests(unittest.TestCase):
    def test_command_palette_filter_grapheme_edit_and_activation(self):
        state = ComponentState("palette", "Commands", focused=True)
        commands = (
            CommandItem("save", "Save file", "Write buffer", "Ctrl+S"),
            CommandItem("jump", "Jump to 界", "Navigate"),
            CommandItem("locked", "Save locked", "Disabled action", enabled=False),
        )
        palette = CommandPalette(commands, max_visible=2, state=state)
        self.assertIsInstance(palette, Component)
        filtered = palette.update(KeyMsg("j", "j"))
        self.assertEqual(filtered.query, "j")
        self.assertEqual(filtered.selected_command.id, "jump")
        unicode_q = palette.update(KeyMsg("界", "界"))
        self.assertEqual(unicode_q.selected_command.id, "jump")
        self.assertEqual(unicode_q.update(KeyMsg("backspace")).query, "")
        blocked = palette.update(KeyMsg("down")).update(KeyMsg("down")).update(KeyMsg("enter"))
        self.assertTrue(blocked.opened)
        self.assertIsNone(blocked.last_command_id)
        activated = palette.update(KeyMsg("enter"))
        self.assertFalse(activated.opened)
        self.assertEqual((activated.last_command_id, activated.activations), ("save", 1))
        self.assertEqual(palette.activations, 0)
        self.assertIn("save", activated.accessibility())
        readonly = replace(palette, state=replace(state, read_only=True))
        self.assertEqual(readonly.update(KeyMsg("a", "a")).query, "")
        self.assertEqual(readonly.update(KeyMsg("down")).selected, 1)
        self.assertEqual(readonly.update(KeyMsg("enter")).activations, 0)
        narrow = replace(palette, width=8)
        self.assertTrue(all(visual_width(line) <= 8 for line in narrow.view().splitlines()))
        self.assertEqual(replace(palette, width=0).view(), "")

    def test_tree_expand_collapse_navigation_and_bounds(self):
        state = ComponentState("files", "Files", focused=True)
        roots = (
            TreeNode("src", "src", (TreeNode("app", "app.py"), TreeNode("ui", "界.py", enabled=False))),
            TreeNode("docs", "docs", (TreeNode("readme", "README.md"),)),
        )
        tree = Tree(roots, height=3, state=state)
        self.assertIsInstance(tree, Component)
        self.assertEqual(len(tree.visible_nodes()), 2)
        expanded = tree.update(KeyMsg("right"))
        self.assertIn("src", expanded.expanded)
        self.assertEqual(len(expanded.visible_nodes()), 4)
        child = expanded.update(KeyMsg("right"))
        self.assertEqual(child.selected_id, "app")
        ran = child.update(KeyMsg("enter"))
        self.assertEqual((ran.last_activated_id, ran.activations), ("app", 1))
        disabled_node = child.update(KeyMsg("down"))
        self.assertEqual(disabled_node.update(KeyMsg("enter")).activations, 0)
        collapsed = disabled_node.update(KeyMsg("left")).update(KeyMsg("left"))
        self.assertNotIn("src", collapsed.expanded)
        self.assertEqual(collapsed.selected_id, "src")
        readonly = replace(tree, state=replace(state, read_only=True))
        self.assertIn("src", readonly.update(KeyMsg("right")).expanded)
        self.assertEqual(readonly.update(KeyMsg("right")).update(KeyMsg("down")).update(KeyMsg("enter")).activations, 0)
        narrow = replace(expanded, width=7)
        lines = narrow.view().splitlines()
        self.assertLessEqual(len(lines), 3)
        self.assertTrue(all(visual_width(line) <= 7 for line in lines))
        self.assertEqual(replace(expanded, height=0).view(), "")
        with self.assertRaises(ValueError):
            Tree((TreeNode("dup", "a"), TreeNode("dup", "b")))

    def test_tabs_skips_disabled_and_keeps_active_visible(self):
        state = ComponentState("tabs", "Views", focused=True)
        items = (
            TabItem("one", "First"),
            TabItem("two", "Blocked", disabled=True),
            TabItem("three", "界Tab"),
            TabItem("four", "Fourth"),
        )
        tabs = Tabs(items, state=state)
        self.assertIsInstance(tabs, Component)
        moved = tabs.update(KeyMsg("right"))
        self.assertEqual(moved.active_tab.id, "three")
        self.assertIn("[界Tab]", moved.view())
        self.assertIn("3 of 4", moved.accessibility())
        self.assertEqual(moved.update(KeyMsg("end")).active_tab.id, "four")
        self.assertEqual(moved.update(KeyMsg("home")).active_tab.id, "one")
        self.assertEqual(Tabs((TabItem("a", "A", disabled=True), TabItem("b", "B"))).active_tab.id, "b")
        narrow = replace(moved, width=10)
        self.assertLessEqual(visual_width(narrow.view()), 10)
        self.assertIn("界Tab", narrow.view())
        self.assertEqual(replace(moved, width=0).view(), "")
        readonly = replace(tabs, state=replace(state, read_only=True))
        self.assertEqual(readonly.update(KeyMsg("right")).active_tab.id, "three")
        disabled = replace(tabs, state=replace(state, disabled=True))
        self.assertEqual(disabled.update(KeyMsg("right")), disabled)

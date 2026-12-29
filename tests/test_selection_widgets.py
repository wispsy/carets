from dataclasses import replace
import unittest

from carets import KeyMsg, Style, Theme
from carets.components import Component, ComponentState, RadioGroup, RichText, SelectMenu, TextSpan
from carets.unicode import visual_width


class SelectionWidgetTests(unittest.TestCase):
    def test_rich_text_wrapping_unicode_scroll_and_accessibility(self):
        theme = Theme(accent=Style(foreground="cyan", bold=True))
        spans = (
            TextSpan("Hi ", "accent"),
            TextSpan("界👩‍💻e\u0301!", "text"),
            TextSpan("\nline2\nline3\nline4", "muted"),
        )
        state = ComponentState("doc", "Summary", focused=True, read_only=True)
        widget = RichText(spans, theme=theme, width=6, height=2, state=state)
        self.assertIsInstance(widget, Component)
        self.assertEqual(widget.measure().width, 6)
        self.assertEqual(widget.measure().height, 2)
        lines = widget.view().splitlines()
        self.assertEqual(len(lines), 2)
        self.assertTrue(all(visual_width(line) <= 6 for line in lines))
        self.assertIn("Summary", widget.accessibility())
        self.assertIn("line4", widget.accessibility())
        scrolled = widget.update(KeyMsg("end"))
        self.assertEqual(widget.scroll, 0)
        self.assertGreater(scrolled.scroll, 0)
        self.assertIn("line4", scrolled.view())
        self.assertEqual(widget.update(KeyMsg("down", action="release")), widget)
        disabled = replace(widget, state=replace(state, disabled=True))
        self.assertEqual(disabled.update(KeyMsg("down")), disabled)
        tiny = replace(widget, width=0, height=0)
        self.assertEqual(tiny.view(), "")
        unwrapped = RichText((TextSpan("abcdefg"),), width=4, wrap=False)
        self.assertEqual(visual_width(unwrapped.view()), 4)

    def test_radio_group_selection_readonly_and_narrow_resize(self):
        state = ComponentState("mode", "Mode", focused=True)
        group = RadioGroup(("Alpha", "界界", "Gamma"), state=state)
        self.assertIsInstance(group, Component)
        moved = group.update(KeyMsg("down"))
        self.assertEqual(moved.selected, 0)
        self.assertEqual(moved.cursor, 1)
        chosen = moved.update(KeyMsg("enter"))
        self.assertEqual(chosen.selected_option, "界界")
        self.assertIn("(o) 界界", chosen.view())
        self.assertIn("界界", chosen.accessibility())
        readonly = replace(group, state=replace(state, read_only=True))
        self.assertEqual(readonly.update(KeyMsg("down")).cursor, 1)
        self.assertEqual(readonly.update(KeyMsg("down")).update(KeyMsg("enter")).selected, 0)
        disabled = replace(group, state=replace(state, disabled=True))
        self.assertEqual(disabled.update(KeyMsg("down")), disabled)
        self.assertIn("disabled", disabled.accessibility())
        narrow = replace(chosen, width=5)
        self.assertTrue(all(visual_width(line) <= 5 for line in narrow.view().splitlines()))
        self.assertEqual(replace(chosen, width=0).view(), "")
        self.assertEqual(RadioGroup(()).update(KeyMsg("enter")).selected_option, None)

    def test_select_menu_open_scroll_commit_cancel_and_bounds(self):
        state = ComponentState("color", "Color", focused=True)
        options = tuple(f"Opt {i} 界" for i in range(10))
        menu = SelectMenu(options, max_visible=3, state=state)
        self.assertIsInstance(menu, Component)
        self.assertFalse(menu.opened)
        self.assertIn("closed", menu.accessibility())
        opened = menu.update(KeyMsg("enter"))
        self.assertTrue(opened.opened)
        self.assertEqual(len(opened.view().splitlines()), 4)
        bottom = opened.update(KeyMsg("end"))
        self.assertEqual(bottom.highlighted, 9)
        self.assertEqual(bottom.offset, 7)
        cancelled = bottom.update(KeyMsg("escape"))
        self.assertFalse(cancelled.opened)
        self.assertEqual(cancelled.selected, 0)
        committed = bottom.update(KeyMsg("space"))
        self.assertFalse(committed.opened)
        self.assertEqual(committed.selected, 9)
        self.assertEqual(menu.selected, 0)
        readonly = replace(opened, state=replace(state, read_only=True))
        self.assertEqual(readonly.update(KeyMsg("down")).highlighted, 1)
        self.assertEqual(readonly.update(KeyMsg("down")).update(KeyMsg("enter")).selected, 0)
        narrow = replace(opened, width=6)
        self.assertTrue(all(visual_width(line) <= 6 for line in narrow.view().splitlines()))
        self.assertEqual(replace(opened, width=0).view(), "")

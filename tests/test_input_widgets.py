from dataclasses import replace
from pathlib import Path
import tempfile
import unittest

from carets import KeyMsg
from carets.components import Component, ComponentState, FileEntry, FilePicker, TextArea, list_directory
from carets.unicode import visual_width


class InputWidgetTests(unittest.TestCase):
    def test_text_area_multiline_grapheme_navigation_scroll_and_readonly(self):
        state = ComponentState("editor", "Notes", focused=True)
        area = TextArea("A界\n👩‍💻e\u0301!\nline3\nline4", width=8, height=2, state=state)
        self.assertIsInstance(area, Component)
        end = area.update(KeyMsg("end"))
        self.assertEqual(end.cursor_position, (0, 3))
        down = end.update(KeyMsg("down"))
        self.assertEqual(down.cursor_position[0], 1)
        entered = down.update(KeyMsg("enter")).update(KeyMsg("z", "z"))
        self.assertIn("z", entered.value)
        self.assertEqual(entered.cursor_position[0], 2)
        back = area.update(KeyMsg("end")).update(KeyMsg("right")).update(KeyMsg("backspace"))
        self.assertNotIn("\n", back.value.splitlines()[0][:2])
        self.assertEqual(back.value.count("\n"), 2)
        deleted = area.update(KeyMsg("down")).update(KeyMsg("delete"))
        self.assertNotIn("👩‍💻", deleted.value)
        scrolled = area.update(KeyMsg("pagedown")).update(KeyMsg("pagedown"))
        self.assertGreater(scrolled.scroll_y, 0)
        readonly = replace(area, state=replace(state, read_only=True))
        self.assertEqual(readonly.update(KeyMsg("down")).cursor_position[0], 1)
        self.assertEqual(readonly.update(KeyMsg("x", "x")).value, area.value)
        self.assertEqual(readonly.update(KeyMsg("enter")).value, area.value)
        for width, height in ((0, 0), (1, 1), (4, 2), (8, 2)):
            resized = replace(scrolled, width=width, height=height)
            lines = resized.view().splitlines()
            self.assertLessEqual(len(lines), height)
            self.assertTrue(all(visual_width(line) <= width for line in lines))
        self.assertIn("line", area.accessibility())

    def test_file_picker_entries_hidden_navigation_and_list_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "sub").mkdir()
            (root / "a.txt").write_text("hello", encoding="utf-8")
            (root / "界.md").write_text("wide", encoding="utf-8")
            (root / ".secret").write_text("hidden", encoding="utf-8")
            entries = list_directory(root)
            self.assertEqual([e.name for e in entries], ["sub", "a.txt", "界.md"])
            all_entries = list_directory(root, include_hidden=True, limit=2)
            self.assertEqual(len(all_entries), 2)
            state = ComponentState("picker", "Files", focused=True)
            picker = FilePicker(str(root), list_directory(root, include_hidden=True), width=20, height=3, state=state)
            self.assertIsInstance(picker, Component)
            self.assertEqual(len(picker.visible_entries), 3)
            opened = picker.update(KeyMsg("enter"))
            self.assertEqual(opened.opened_directory, str(root / "sub"))
            chosen = picker.update(KeyMsg("down")).update(KeyMsg("enter"))
            self.assertEqual(chosen.selected_path, str(root / "a.txt"))
            parent = picker.update(KeyMsg("left"))
            self.assertEqual(parent.opened_directory, str(root.parent))
            shown = picker.update(KeyMsg(".", "."))
            self.assertTrue(shown.show_hidden)
            self.assertEqual(len(shown.visible_entries), 4)
            readonly = replace(picker, state=replace(state, read_only=True))
            self.assertEqual(readonly.update(KeyMsg("down")).selected, 1)
            self.assertIsNone(readonly.update(KeyMsg("down")).update(KeyMsg("enter")).selected_path)
            for width, height in ((0, 0), (1, 1), (6, 2), (20, 3)):
                resized = replace(picker, width=width, height=height)
                lines = resized.view().splitlines()
                self.assertLessEqual(len(lines), height)
                self.assertTrue(all(visual_width(line) <= width for line in lines))
            self.assertIn("a.txt", chosen.update(KeyMsg("down")).accessibility())
            updated = opened.with_entries(str(root / "sub"), (FileEntry("x.py", str(root / "sub" / "x.py")),))
            self.assertIsNone(updated.opened_directory)
            self.assertEqual(updated.current_entry.name, "x.py")

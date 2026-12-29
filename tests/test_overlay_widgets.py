from dataclasses import replace
import unittest

from carets import FocusManager, KeyMsg
from carets.components import Component, ComponentState, Dialog, Notification
from carets.unicode import visual_width


class OverlayWidgetTests(unittest.TestCase):
    def test_dialog_actions_dismiss_modal_scope_and_narrow_resize(self):
        state = ComponentState("confirm", "Delete item", focused=True)
        dialog = Dialog("Delete 界?", "This cannot be undone.", ("Cancel", "Delete"), width=24, state=state)
        self.assertIsInstance(dialog, Component)
        self.assertIn("Delete 界?", dialog.view())
        moved = dialog.update(KeyMsg("right"))
        self.assertEqual(moved.selected_action, 1)
        confirmed = moved.update(KeyMsg("enter"))
        self.assertFalse(confirmed.opened)
        self.assertEqual(confirmed.result, "Delete")
        self.assertEqual(confirmed.view(), "")
        self.assertEqual(confirmed.measure().width, 0)
        self.assertIn("Delete", confirmed.accessibility())
        self.assertTrue(dialog.opened)
        dismissed = dialog.update(KeyMsg("escape"))
        self.assertFalse(dismissed.opened)
        self.assertEqual(dismissed.result, "dismiss")
        readonly = replace(dialog, state=replace(state, read_only=True))
        self.assertEqual(readonly.update(KeyMsg("right")).selected_action, 1)
        self.assertTrue(readonly.update(KeyMsg("enter")).opened)
        self.assertTrue(readonly.update(KeyMsg("escape")).opened)
        for width, height in ((0, 0), (1, 1), (3, 2), (10, 3), (24, 6)):
            resized = replace(dialog, width=width, height=height)
            lines = resized.view().splitlines()
            self.assertLessEqual(len(lines), height)
            self.assertTrue(all(visual_width(line) <= width for line in lines))
        focus = FocusManager()
        focus.register("body")
        focus.add_scope("dialog")
        focus.register("confirm", scope="dialog")
        focus.activate("dialog", modal=True)
        focus.dismiss()
        self.assertEqual(focus.focused, "body")

    def test_notification_severities_dismiss_and_bounds(self):
        state = ComponentState("toast", "Status", focused=True)
        note = Notification("Saved 界👩‍💻", severity="success", title="Build", width=18, state=state)
        self.assertIsInstance(note, Component)
        self.assertEqual(note.theme_role, "success")
        self.assertIn("[OK]", note.view())
        self.assertTrue(all(visual_width(line) <= 18 for line in note.view().splitlines()))
        dismissed = note.update(KeyMsg("escape"))
        self.assertTrue(dismissed.dismissed)
        self.assertEqual(dismissed.view(), "")
        self.assertIn("dismissed", dismissed.accessibility())
        self.assertFalse(note.dismissed)
        sticky = replace(note, dismissible=False)
        self.assertEqual(sticky.update(KeyMsg("escape")), sticky)
        readonly = replace(note, state=replace(state, read_only=True))
        self.assertEqual(readonly.update(KeyMsg("enter")), readonly)
        self.assertEqual(replace(note, width=0).view(), "")
        with self.assertRaises(ValueError):
            Notification("bad", severity="fatal")

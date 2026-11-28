"""Unit tests for Clippy's ShortcutStateMachine and SlotManager."""

from __future__ import annotations

import threading
import time
import unittest

from clippy.core.config import ClippyConfig
from clippy.core.slots import SlotItem, SlotManager, make_preview
from clippy.core.state_machine import KeyEvent, ShortcutStateMachine


class TestSlotManager(unittest.TestCase):
    def test_set_get_clear_slots(self) -> None:
        sm = SlotManager()
        changes = []
        sm.add_listener(lambda: changes.append(True))

        sm.set_slot(1, SlotItem(payload="hello", preview=make_preview("hello\nworld")))
        self.assertEqual(sm.get_slot(1).preview, "hello world")
        self.assertIsNone(sm.get_slot(2))
        self.assertEqual(len(changes), 1)

        sm.clear_slot(1)
        self.assertIsNone(sm.get_slot(1))
        self.assertEqual(len(changes), 2)

    def test_preview_truncation(self) -> None:
        long_text = "a" * 60
        preview = make_preview(long_text, max_len=20)
        self.assertEqual(len(preview), 20)
        self.assertTrue(preview.endswith("…"))


class TestShortcutStateMachine(unittest.TestCase):
    def setUp(self) -> None:
        self.config = ClippyConfig(
            chord_mode=True,
            direct_mode=True,
            chord_window_ms=400,
            paste_hold_ms=80,
        )
        self.events: list[tuple] = []
        self.done = threading.Event()

        def on_copy(slot: int, already_copied: bool) -> None:
            self.events.append(("copy", slot, already_copied))
            self.done.set()

        def on_paste(slot: int) -> None:
            self.events.append(("paste", slot))
            self.done.set()

        def on_normal_paste() -> None:
            self.events.append(("normal_paste",))
            self.done.set()

        self.sm = ShortcutStateMachine(
            config=self.config,
            on_copy_to_slot=on_copy,
            on_paste_from_slot=on_paste,
            on_emit_normal_paste=on_normal_paste,
        )

    def test_chord_copy_passes_cmd_c_and_swallows_digit(self) -> None:
        swallow_c = self.sm.handle_event(
            KeyEvent("key_down", "c", primary=True, secondary=False, alt=False, shift=False)
        )
        self.assertFalse(swallow_c)

        swallow_1 = self.sm.handle_event(
            KeyEvent("key_down", "1", primary=True, secondary=False, alt=False, shift=False)
        )
        self.assertTrue(swallow_1)
        self.assertTrue(self.done.wait(0.5))
        self.assertEqual(self.events, [("copy", 1, True)])

    def test_chord_paste_cancels_normal_paste_and_pastes_slot(self) -> None:
        swallow_v = self.sm.handle_event(
            KeyEvent("key_down", "v", primary=True, secondary=False, alt=False, shift=False)
        )
        self.assertTrue(swallow_v)

        swallow_3 = self.sm.handle_event(
            KeyEvent("key_down", "3", primary=True, secondary=False, alt=False, shift=False)
        )
        self.assertTrue(swallow_3)
        self.assertTrue(self.done.wait(0.5))
        time.sleep(0.12)
        self.assertEqual(self.events, [("paste", 3)])

    def test_normal_quick_paste_flushes_on_primary_release(self) -> None:
        self.sm.handle_event(
            KeyEvent("key_down", "v", primary=True, secondary=False, alt=False, shift=False)
        )
        self.sm.handle_event(
            KeyEvent("flags_changed", None, primary=False, secondary=False, alt=False, shift=False)
        )
        self.assertTrue(self.done.wait(0.5))
        self.assertEqual(self.events, [("normal_paste",)])

    def test_direct_mode_copy_and_paste(self) -> None:
        swallow_copy = self.sm.handle_event(
            KeyEvent("key_down", "5", primary=True, secondary=True, alt=False, shift=False)
        )
        self.assertTrue(swallow_copy)
        self.assertTrue(self.done.wait(0.5))
        self.assertEqual(self.events, [("copy", 5, False)])

        self.done.clear()
        self.events.clear()

        swallow_paste = self.sm.handle_event(
            KeyEvent("key_down", "5", primary=True, secondary=False, alt=True, shift=False)
        )
        self.assertTrue(swallow_paste)
        self.assertTrue(self.done.wait(0.5))
        self.assertEqual(self.events, [("paste", 5)])


if __name__ == "__main__":
    unittest.main()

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

        sm.set_slot(9, SlotItem(payload="nine", preview="nine"))
        sm.clear_all()
        self.assertIsNone(sm.get_slot(9))
        self.assertEqual(sm.get_all_previews(), {i: None for i in range(1, 10)})

    def test_out_of_range_slots_are_ignored(self) -> None:
        sm = SlotManager()
        sm.set_slot(0, SlotItem(payload="x", preview="x"))
        sm.set_slot(10, SlotItem(payload="x", preview="x"))
        self.assertEqual(sm.get_all_previews(), {i: None for i in range(1, 10)})

    def test_preview_truncation(self) -> None:
        long_text = "a" * 60
        preview = make_preview(long_text, max_len=20)
        self.assertEqual(len(preview), 20)
        self.assertTrue(preview.endswith("…"))

    def test_preview_fallback(self) -> None:
        self.assertEqual(make_preview(None), "Clipboard Data")
        self.assertEqual(make_preview("   \n\t "), "Clipboard Data")
        self.assertEqual(make_preview(None, fallback="Image"), "Image")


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

    def _key_down(
        self,
        key: str,
        primary: bool = True,
        secondary: bool = False,
        alt: bool = False,
        shift: bool = False,
        is_repeat: bool = False,
    ) -> bool:
        return self.sm.handle_event(
            KeyEvent(
                "key_down",
                key,
                primary=primary,
                secondary=secondary,
                alt=alt,
                shift=shift,
                is_repeat=is_repeat,
            )
        )

    def _key_up(self, key: str, primary: bool = True) -> bool:
        return self.sm.handle_event(
            KeyEvent("key_up", key, primary=primary, secondary=False, alt=False, shift=False)
        )

    def _release_primary(self) -> bool:
        return self.sm.handle_event(
            KeyEvent("flags_changed", None, primary=False, secondary=False, alt=False, shift=False)
        )

    # --- Chord Mode ---------------------------------------------------------

    def test_chord_copy_passes_cmd_c_and_swallows_digit(self) -> None:
        swallow_c = self._key_down("c")
        self.assertFalse(swallow_c)

        swallow_1 = self._key_down("1")
        self.assertTrue(swallow_1)
        self.assertTrue(self.done.wait(0.5))
        self.assertEqual(self.events, [("copy", 1, True)])

    def test_chord_paste_cancels_normal_paste_and_pastes_slot(self) -> None:
        swallow_v = self._key_down("v")
        self.assertTrue(swallow_v)

        swallow_3 = self._key_down("3")
        self.assertTrue(swallow_3)
        self.assertTrue(self.done.wait(0.5))
        time.sleep(0.12)
        self.assertEqual(self.events, [("paste", 3)])

    def test_normal_quick_paste_flushes_on_primary_release(self) -> None:
        self._key_down("v")
        self._release_primary()
        self.assertTrue(self.done.wait(0.5))
        self.assertEqual(self.events, [("normal_paste",)])

    def test_paste_chord_timeout_flushes_normal_paste(self) -> None:
        self.assertTrue(self._key_down("v"))
        self.assertTrue(self.done.wait(0.5))
        self.assertEqual(self.events, [("normal_paste",)])

        # After the timeout a digit must pass through untouched.
        self.assertFalse(self._key_down("2"))
        time.sleep(0.05)
        self.assertEqual(self.events, [("normal_paste",)])

    def test_other_key_while_paste_pending_flushes_and_passes_through(self) -> None:
        self.assertTrue(self._key_down("v"))
        self.assertFalse(self._key_down("a"))
        self.assertTrue(self.done.wait(0.5))
        self.assertEqual(self.events, [("normal_paste",)])

        self.assertFalse(self._key_down("1"))
        time.sleep(0.05)
        self.assertEqual(self.events, [("normal_paste",)])

    def test_copy_chord_while_paste_pending_keeps_pending_paste(self) -> None:
        self.assertTrue(self._key_down("v"))
        self.assertFalse(self._key_down("c"))
        self.assertTrue(self.done.wait(0.5))
        self.assertEqual(self.events, [("normal_paste",)])

        self.done.clear()
        self.assertTrue(self._key_down("4"))
        self.assertTrue(self.done.wait(0.5))
        self.assertEqual(self.events, [("normal_paste",), ("copy", 4, True)])

    def test_other_key_disarms_copy_chord(self) -> None:
        self.assertFalse(self._key_down("c"))
        self.assertFalse(self._key_down("a"))
        self.assertFalse(self._key_down("1"))
        time.sleep(0.05)
        self.assertEqual(self.events, [])

    def test_copy_chord_expires(self) -> None:
        self.config.chord_window_ms = 40
        self.assertFalse(self._key_down("c"))
        time.sleep(0.08)
        self.assertFalse(self._key_down("1"))
        time.sleep(0.05)
        self.assertEqual(self.events, [])

    def test_repeat_of_consumed_chord_digit_is_swallowed(self) -> None:
        self._key_down("c")
        self.assertTrue(self._key_down("1"))
        self.assertTrue(self.done.wait(0.5))
        self.assertEqual(self.events, [("copy", 1, True)])

        self.done.clear()
        self.assertTrue(self._key_down("1", is_repeat=True))
        time.sleep(0.05)
        self.assertFalse(self.done.is_set())
        self.assertEqual(self.events, [("copy", 1, True)])

        # Releasing the digit ends suppression: a fresh Cmd+1 is no longer armed.
        self.assertFalse(self._key_up("1"))
        self.assertFalse(self._key_down("1"))
        time.sleep(0.05)
        self.assertEqual(self.events, [("copy", 1, True)])

    # --- Direct Mode --------------------------------------------------------

    def test_direct_mode_copy_and_paste(self) -> None:
        swallow_copy = self._key_down("5", secondary=True)
        self.assertTrue(swallow_copy)
        self.assertTrue(self.done.wait(0.5))
        self.assertEqual(self.events, [("copy", 5, False)])

        self.done.clear()
        self.events.clear()

        swallow_paste = self._key_down("5", alt=True)
        self.assertTrue(swallow_paste)
        self.assertTrue(self.done.wait(0.5))
        self.assertEqual(self.events, [("paste", 5)])

    def test_direct_mode_digit_repeat_is_ignored(self) -> None:
        self.assertTrue(self._key_down("5", secondary=True))
        self.assertTrue(self.done.wait(0.5))

        self.done.clear()
        self.assertTrue(self._key_down("5", secondary=True, is_repeat=True))
        time.sleep(0.05)
        self.assertFalse(self.done.is_set())
        self.assertEqual(self.events, [("copy", 5, False)])

    def test_non_matching_modifier_digit_passes_through(self) -> None:
        self.assertFalse(self._key_down("5", shift=True))
        self.assertFalse(self._key_down("5", secondary=True, alt=True))
        time.sleep(0.05)
        self.assertEqual(self.events, [])

    # --- Toggles ------------------------------------------------------------

    def test_direct_mode_can_be_disabled(self) -> None:
        self.config.direct_mode = False
        self.assertFalse(self._key_down("5", secondary=True))
        self.assertFalse(self._key_down("5", alt=True))
        self.assertFalse(self._key_down("5"))  # chord mode is still on: Cmd+5 unarmed
        time.sleep(0.05)
        self.assertEqual(self.events, [])

    def test_chord_mode_can_be_disabled(self) -> None:
        self.config.chord_mode = False
        self.assertFalse(self._key_down("c"))
        self.assertFalse(self._key_down("1"))
        self.assertFalse(self._key_down("v"))
        time.sleep(0.12)
        self.assertEqual(self.events, [])


if __name__ == "__main__":
    unittest.main()

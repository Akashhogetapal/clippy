"""Unit tests for ClippyController clipboard logic using a fake backend."""

from __future__ import annotations

import unittest

from clippy.core.config import ClippyConfig
from clippy.core.slots import SlotItem
from clippy.main import ClippyController


class FakeBackend:
    """In-memory stand-in for a platform backend."""

    def __init__(self) -> None:
        self.clipboard: SlotItem | None = None
        self.sequence = 0
        self.copy_calls = 0
        self.paste_calls = 0
        self.toasts: list[tuple[str, str]] = []
        self.copy_changes_clipboard = True
        self.on_copy = None
        self.on_paste = None

    def get_clipboard_sequence(self) -> int:
        return self.sequence

    def snapshot_clipboard(self) -> SlotItem | None:
        return self.clipboard

    def write_clipboard(self, item: SlotItem) -> None:
        self.clipboard = item
        self.sequence += 1

    def synthesize_copy(self) -> None:
        self.copy_calls += 1
        if self.on_copy is not None:
            self.on_copy()
        elif self.copy_changes_clipboard:
            self.write_clipboard(SlotItem(payload="copied", preview="copied"))

    def synthesize_paste(self) -> None:
        self.paste_calls += 1
        if self.on_paste is not None:
            self.on_paste()

    def show_toast(self, title: str, subtitle: str = "") -> None:
        self.toasts.append((title, subtitle))

    def stop_hook(self) -> None:
        pass


class TestClippyController(unittest.TestCase):
    def _make_controller(self, **config_kwargs) -> tuple[ClippyController, FakeBackend]:
        config = ClippyConfig(**config_kwargs)
        backend = FakeBackend()
        controller = ClippyController(config=config, backend=backend, tray=object())
        controller.COPY_WAIT_S = 0.05
        controller.PASTE_SETTLE_S = 0.0
        controller.RESTORE_DELAY_S = 0.01
        return controller, backend

    def test_copy_waits_for_clipboard_change_and_stores_slot(self) -> None:
        controller, backend = self._make_controller()
        controller.copy_to_slot(3, already_copied=False)

        self.assertEqual(backend.copy_calls, 1)
        self.assertEqual(controller.slots.get_slot(3).preview, "copied")
        self.assertEqual(backend.toasts[-1], ("Copied → Slot 3", "copied"))

    def test_copy_reports_when_clipboard_did_not_change(self) -> None:
        controller, backend = self._make_controller()
        backend.copy_changes_clipboard = False

        controller.copy_to_slot(2, already_copied=False)

        self.assertIsNone(controller.slots.get_slot(2))
        self.assertEqual(backend.toasts[-1], ("Slot 2", "Nothing copied"))

    def test_chord_copy_snapshots_without_synthesizing_copy(self) -> None:
        controller, backend = self._make_controller()
        backend.clipboard = SlotItem(payload="already", preview="already")

        controller.copy_to_slot(1, already_copied=True)

        self.assertEqual(backend.copy_calls, 0)
        self.assertEqual(controller.slots.get_slot(1).preview, "already")

    def test_paste_empty_slot_does_nothing(self) -> None:
        controller, backend = self._make_controller()
        backend.clipboard = SlotItem(payload="main", preview="main")

        controller.paste_from_slot(7)

        self.assertEqual(backend.paste_calls, 0)
        self.assertEqual(backend.clipboard.payload, "main")
        self.assertEqual(backend.toasts[-1], ("Slot 7 is empty", ""))

    def test_paste_restores_main_clipboard(self) -> None:
        controller, backend = self._make_controller(restore_clipboard=True)
        backend.clipboard = SlotItem(payload="main", preview="main")
        controller.slots.set_slot(1, SlotItem(payload="slot-one", preview="slot-one"))

        controller.paste_from_slot(1)

        self.assertEqual(backend.paste_calls, 1)
        self.assertEqual(backend.clipboard.payload, "main")
        self.assertEqual(backend.toasts[-1], ("Pasted ← Slot 1", "slot-one"))

    def test_paste_can_leave_slot_content_on_clipboard(self) -> None:
        controller, backend = self._make_controller(restore_clipboard=False)
        backend.clipboard = SlotItem(payload="main", preview="main")
        controller.slots.set_slot(1, SlotItem(payload="slot-one", preview="slot-one"))

        controller.paste_from_slot(1)

        self.assertEqual(backend.paste_calls, 1)
        self.assertEqual(backend.clipboard.payload, "slot-one")

    def test_paste_does_not_clobber_clipboard_changed_during_paste(self) -> None:
        controller, backend = self._make_controller(restore_clipboard=True)
        backend.clipboard = SlotItem(payload="main", preview="main")
        controller.slots.set_slot(1, SlotItem(payload="slot-one", preview="slot-one"))

        def user_copies_something_new() -> None:
            backend.write_clipboard(SlotItem(payload="fresh copy", preview="fresh copy"))

        backend.on_paste = user_copies_something_new
        controller.paste_from_slot(1)

        self.assertEqual(backend.clipboard.payload, "fresh copy")

    def test_copy_slot_to_main(self) -> None:
        controller, backend = self._make_controller()
        controller.slots.set_slot(9, SlotItem(payload="nine", preview="nine"))

        controller.copy_slot_to_main(9)

        self.assertEqual(backend.clipboard.payload, "nine")
        self.assertEqual(backend.toasts[-1], ("Slot 9 → Main Clipboard", "nine"))


if __name__ == "__main__":
    unittest.main()

"""Main entry point wiring the OS backend, slot manager, state machine, and tray UI."""

from __future__ import annotations

import threading
import time

from clippy.core.config import ClippyConfig
from clippy.core.slots import SlotManager
from clippy.core.state_machine import ShortcutStateMachine
from clippy.platform import get_platform_backend
from clippy.ui.tray import ClippyTrayApp


class ClippyController:
    """Coordinates clipboard operations between the state machine and OS backend."""

    def __init__(self) -> None:
        self.config = ClippyConfig.load()
        self.slots = SlotManager()
        self.backend = get_platform_backend()
        self._clipboard_lock = threading.Lock()
        self.state_machine = ShortcutStateMachine(
            config=self.config,
            on_copy_to_slot=self.copy_to_slot,
            on_paste_from_slot=self.paste_from_slot,
            on_emit_normal_paste=self.backend.synthesize_paste,
        )
        self.tray = ClippyTrayApp(
            backend=self.backend,
            slots=self.slots,
            config=self.config,
            on_copy_slot_to_main=self.copy_slot_to_main,
            on_quit=self.stop,
        )

    def copy_to_slot(self, slot: int, already_copied: bool) -> None:
        """Capture the current selection (or newly copied clipboard) into slot 1..9."""
        with self._clipboard_lock:
            before_seq = self.backend.get_clipboard_sequence()
            if not already_copied:
                self.backend.synthesize_copy()

            # Wait briefly for the active app to finish writing to the clipboard
            deadline = time.monotonic() + 0.30
            while time.monotonic() < deadline:
                if self.backend.get_clipboard_sequence() != before_seq:
                    break
                time.sleep(0.015)

            item = self.backend.snapshot_clipboard()
            if item is None:
                self.backend.show_toast(f"Slot {slot}", "Nothing to copy")
                return

            self.slots.set_slot(slot, item)
            self.backend.show_toast(f"Copied → Slot {slot}", item.preview)

    def paste_from_slot(self, slot: int) -> None:
        """Paste the contents of slot 1..9 into the active application."""
        with self._clipboard_lock:
            item = self.slots.get_slot(slot)
            if item is None:
                self.backend.show_toast(f"Slot {slot} is empty")
                return

            saved_main = (
                self.backend.snapshot_clipboard()
                if self.config.restore_clipboard
                else None
            )
            self.backend.write_clipboard(item)
            time.sleep(0.025)
            self.backend.synthesize_paste()
            self.backend.show_toast(f"Pasted ← Slot {slot}", item.preview)

            if saved_main is not None:
                time.sleep(0.18)
                self.backend.write_clipboard(saved_main)

    def copy_slot_to_main(self, slot: int) -> None:
        """Place a slot's contents into the main system clipboard (from tray menu)."""
        with self._clipboard_lock:
            item = self.slots.get_slot(slot)
            if item is not None:
                self.backend.write_clipboard(item)
                self.backend.show_toast(f"Slot {slot} → Main Clipboard", item.preview)

    def start(self) -> None:
        def _on_tray_ready() -> None:
            self.backend.start_hook(
                on_event=self.state_machine.handle_event,
                on_permission_change=lambda _ok: self.tray.refresh_menu(),
            )

        self.tray.run(on_ready=_on_tray_ready)

    def stop(self) -> None:
        self.backend.stop_hook()


def main() -> None:
    app = ClippyController()
    app.start()


if __name__ == "__main__":
    main()

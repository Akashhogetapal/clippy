"""Main entry point wiring the OS backend, slot manager, state machine, and tray UI."""

from __future__ import annotations

import threading
import time
from typing import Any, Optional

from clippy.core.config import ClippyConfig
from clippy.core.slots import SlotManager
from clippy.core.state_machine import ShortcutStateMachine
from clippy.platform import PlatformBackend, get_platform_backend


class ClippyController:
    """Coordinates clipboard operations between the state machine and OS backend."""

    COPY_WAIT_S = 0.35      # Max time to wait for the active app to finish copying
    PASTE_SETTLE_S = 0.025  # Short delay between writing the clipboard and pasting
    RESTORE_DELAY_S = 0.35  # Delay before restoring the main clipboard after a paste

    def __init__(
        self,
        config: Optional[ClippyConfig] = None,
        backend: Optional[PlatformBackend] = None,
        tray: Optional[Any] = None,
    ) -> None:
        self.config = config if config is not None else ClippyConfig.load()
        self.slots = SlotManager()
        self.backend = backend if backend is not None else get_platform_backend()
        self._clipboard_lock = threading.Lock()
        self.state_machine = ShortcutStateMachine(
            config=self.config,
            on_copy_to_slot=self.copy_to_slot,
            on_paste_from_slot=self.paste_from_slot,
            on_emit_normal_paste=self.backend.synthesize_paste,
        )
        if tray is None:
            # Imported lazily so the core/controller can be used without a GUI backend.
            from clippy.ui.tray import ClippyTrayApp

            tray = ClippyTrayApp(
                backend=self.backend,
                slots=self.slots,
                config=self.config,
                on_copy_slot_to_main=self.copy_slot_to_main,
                on_quit=self.stop,
            )
        self.tray = tray

    def copy_to_slot(self, slot: int, already_copied: bool) -> None:
        """Capture the current selection (or newly copied clipboard) into slot 1..9."""
        with self._clipboard_lock:
            if not already_copied:
                before_seq = self.backend.get_clipboard_sequence()
                self.backend.synthesize_copy()

                # Wait briefly for the active app to finish writing to the clipboard.
                deadline = time.monotonic() + self.COPY_WAIT_S
                changed = False
                while time.monotonic() < deadline:
                    if self.backend.get_clipboard_sequence() != before_seq:
                        changed = True
                        break
                    time.sleep(0.015)
                if not changed:
                    self.backend.show_toast(f"Slot {slot}", "Nothing copied")
                    return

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
            slot_seq = self.backend.get_clipboard_sequence()
            time.sleep(self.PASTE_SETTLE_S)
            self.backend.synthesize_paste()
            self.backend.show_toast(f"Pasted ← Slot {slot}", item.preview)

            if saved_main is not None:
                time.sleep(self.RESTORE_DELAY_S)
                # Only restore if the slot content is still on the clipboard, so we
                # never overwrite something the user copied in the meantime.
                if self.backend.get_clipboard_sequence() == slot_seq:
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

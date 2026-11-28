"""OS-agnostic shortcut state machine for Chord Mode and Direct Mode."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Callable, Optional

from .config import ClippyConfig

DIGIT_KEYS = frozenset({"1", "2", "3", "4", "5", "6", "7", "8", "9"})


@dataclass(frozen=True)
class KeyEvent:
    """Normalized keyboard event produced by macOS or Windows OS hooks."""

    kind: str               # "key_down" | "key_up" | "flags_changed"
    key: Optional[str]      # "c", "v", "1".."9", or None
    primary: bool           # Cmd (macOS) or Ctrl (Windows)
    secondary: bool         # Ctrl (macOS) or Shift (Windows) — Direct Copy modifier
    alt: bool               # Option (macOS) or Alt (Windows) — Direct Paste modifier
    shift: bool             # Shift
    is_repeat: bool = False


class ShortcutStateMachine:
    """Decides whether to swallow key events and dispatches slot copy/paste actions.

    Chord Mode:
      - Copy:  Primary + C (passes through immediately) then 1..9 within chord_window_ms
      - Paste: Primary + V (held up to paste_hold_ms or until Primary release) then 1..9

    Direct Mode (zero delay):
      - Copy:  Primary + Secondary + 1..9
      - Paste: Primary + Alt + 1..9
    """

    def __init__(
        self,
        config: ClippyConfig,
        on_copy_to_slot: Callable[[int, bool], None],
        on_paste_from_slot: Callable[[int], None],
        on_emit_normal_paste: Callable[[], None],
    ) -> None:
        self.config = config
        self._on_copy_to_slot = on_copy_to_slot
        self._on_paste_from_slot = on_paste_from_slot
        self._on_emit_normal_paste = on_emit_normal_paste

        self._lock = threading.Lock()
        self._copy_armed_until: float = 0.0
        self._paste_pending: bool = False
        self._suppress_v_repeats: bool = False
        self._paste_timer: Optional[threading.Timer] = None

    def _cancel_paste_timer_locked(self) -> None:
        if self._paste_timer is not None:
            self._paste_timer.cancel()
            self._paste_timer = None
        self._paste_pending = False

    def _on_paste_timeout(self) -> None:
        should_emit = False
        with self._lock:
            if self._paste_pending:
                self._paste_pending = False
                self._paste_timer = None
                should_emit = True
        if should_emit:
            self._on_emit_normal_paste()

    def _spawn(self, fn: Callable, *args) -> None:
        threading.Thread(target=fn, args=args, daemon=True).start()

    def handle_event(self, event: KeyEvent) -> bool:
        """Process a normalized key event.

        Returns True if the OS hook should SWALLOW the event, False to pass it through.
        """
        now = time.monotonic()

        with self._lock:
            # 1. If Primary modifier (Cmd/Ctrl) is released while a paste chord is waiting,
            #    flush the normal Cmd/Ctrl+V immediately so quick taps feel instant.
            if not event.primary:
                self._copy_armed_until = 0.0
                self._suppress_v_repeats = False
                if self._paste_pending:
                    self._cancel_paste_timer_locked()
                    self._spawn(self._on_emit_normal_paste)
                return False

            if event.kind == "key_up":
                if event.key == "v":
                    self._suppress_v_repeats = False
                return False

            if event.kind != "key_down":
                return False

            # 2. Direct Mode (zero-delay modifier + digit shortcuts)
            if self.config.direct_mode and event.key in DIGIT_KEYS:
                slot = int(event.key)
                if event.primary and event.secondary and not event.alt:
                    self._copy_armed_until = 0.0
                    self._cancel_paste_timer_locked()
                    self._spawn(self._on_copy_to_slot, slot, False)
                    return True
                if event.primary and event.alt and not event.secondary:
                    self._copy_armed_until = 0.0
                    self._cancel_paste_timer_locked()
                    self._spawn(self._on_paste_from_slot, slot)
                    return True

            # 3. Chord Mode (Primary + C/V + 1..9)
            if not self.config.chord_mode:
                return False

            pure_primary = event.primary and not event.secondary and not event.alt and not event.shift

            # 3a. Primary + C pressed -> let normal copy pass through, arm copy slot window
            if pure_primary and event.key == "c":
                self._cancel_paste_timer_locked()
                self._copy_armed_until = now + (self.config.chord_window_ms / 1000.0)
                return False

            # 3b. Primary + V pressed -> hold while Cmd/Ctrl is held to see if 1..9 follows
            if pure_primary and event.key == "v":
                if event.is_repeat:
                    return self._paste_pending or self._suppress_v_repeats
                self._copy_armed_until = 0.0
                if not self._paste_pending:
                    self._paste_pending = True
                    timer = threading.Timer(
                        self.config.paste_hold_ms / 1000.0,
                        self._on_paste_timeout,
                    )
                    timer.daemon = True
                    self._paste_timer = timer
                    timer.start()
                    return True
                return True

            # 3c. Digit 1..9 pressed while armed
            if pure_primary and event.key in DIGIT_KEYS:
                slot = int(event.key)
                if self._paste_pending:
                    self._cancel_paste_timer_locked()
                    self._suppress_v_repeats = True
                    self._spawn(self._on_paste_from_slot, slot)
                    return True
                if now <= self._copy_armed_until:
                    self._copy_armed_until = 0.0
                    self._spawn(self._on_copy_to_slot, slot, True)
                    return True

            # 3d. Any other key pressed while paste is pending -> flush normal paste first
            if self._paste_pending:
                self._cancel_paste_timer_locked()
                self._spawn(self._on_emit_normal_paste)

            return False

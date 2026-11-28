"""Thread-safe 9-slot clipboard storage."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Optional


@dataclass
class SlotItem:
    """A snapshot of clipboard contents stored in a numbered slot."""

    payload: Any  # Platform-native clipboard snapshot
    preview: str
    updated_at: float = field(default_factory=time.time)


def make_preview(text: Optional[str], fallback: str = "Clipboard Data", max_len: int = 38) -> str:
    """Produce a single-line compact preview for the tray menu and HUD."""
    if not text:
        return fallback
    cleaned = " ".join(text.strip().split())
    if not cleaned:
        return fallback
    if len(cleaned) > max_len:
        return cleaned[: max_len - 1] + "…"
    return cleaned


class SlotManager:
    """Manages numbered clipboard slots 1 through 9."""

    NUM_SLOTS = 9

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._slots: dict[int, SlotItem] = {}
        self._listeners: list[Callable[[], None]] = []

    def add_listener(self, callback: Callable[[], None]) -> None:
        with self._lock:
            self._listeners.append(callback)

    def _notify(self) -> None:
        with self._lock:
            listeners = list(self._listeners)
        for cb in listeners:
            try:
                cb()
            except Exception:
                pass

    def set_slot(self, slot: int, item: SlotItem) -> None:
        if not 1 <= slot <= self.NUM_SLOTS:
            return
        with self._lock:
            self._slots[slot] = item
        self._notify()

    def get_slot(self, slot: int) -> Optional[SlotItem]:
        with self._lock:
            return self._slots.get(slot)

    def clear_slot(self, slot: int) -> None:
        with self._lock:
            removed = self._slots.pop(slot, None) is not None
        if removed:
            self._notify()

    def clear_all(self) -> None:
        with self._lock:
            had_items = bool(self._slots)
            self._slots.clear()
        if had_items:
            self._notify()

    def get_all_previews(self) -> dict[int, Optional[str]]:
        with self._lock:
            return {
                i: (self._slots[i].preview if i in self._slots else None)
                for i in range(1, self.NUM_SLOTS + 1)
            }

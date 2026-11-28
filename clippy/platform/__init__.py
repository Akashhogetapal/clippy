"""Platform abstraction layer for macOS and Windows native hooks & clipboard."""

from __future__ import annotations

import sys
from abc import ABC, abstractmethod
from typing import Callable, Optional

from clippy.core.slots import SlotItem
from clippy.core.state_machine import KeyEvent


class PlatformBackend(ABC):
    """Interface implemented by macOS (CGEventTap) and Windows (Win32 Hook) backends."""

    @property
    @abstractmethod
    def os_name(self) -> str:
        """Human-readable OS name."""

    @property
    @abstractmethod
    def shortcut_labels(self) -> dict[str, str]:
        """OS-appropriate shortcut strings for menu labels."""

    @property
    def has_permission(self) -> bool:
        """True if OS keyboard interception permission is granted."""
        return True

    def open_permission_settings(self) -> None:
        """Open OS settings page to grant keyboard hook permissions (macOS)."""

    @abstractmethod
    def start_hook(
        self,
        on_event: Callable[[KeyEvent], bool],
        on_permission_change: Optional[Callable[[bool], None]] = None,
    ) -> None:
        """Start the global keyboard hook in a background thread."""

    @abstractmethod
    def stop_hook(self) -> None:
        """Stop the global keyboard hook cleanly."""

    @abstractmethod
    def get_clipboard_sequence(self) -> int:
        """Return a monotonically changing integer whenever the system clipboard updates."""

    @abstractmethod
    def snapshot_clipboard(self) -> Optional[SlotItem]:
        """Read the current system clipboard into a SlotItem."""

    @abstractmethod
    def write_clipboard(self, item: SlotItem) -> None:
        """Write a SlotItem back to the system clipboard."""

    @abstractmethod
    def synthesize_copy(self) -> None:
        """Emit a synthetic Cmd+C (macOS) or Ctrl+C (Windows) tagged so Clippy ignores it."""

    @abstractmethod
    def synthesize_paste(self) -> None:
        """Emit a synthetic Cmd+V (macOS) or Ctrl+V (Windows) tagged so Clippy ignores it."""

    def show_toast(self, title: str, subtitle: str = "") -> None:
        """Show a subtle non-intrusive feedback toast if supported."""


def get_platform_backend() -> PlatformBackend:
    """Return the native backend for the current operating system."""
    if sys.platform == "darwin":
        from .macos import MacOSBackend

        return MacOSBackend()
    if sys.platform == "win32":
        from .windows import WindowsBackend

        return WindowsBackend()
    raise RuntimeError(
        f"Unsupported OS '{sys.platform}'. Clippy supports macOS and Windows."
    )

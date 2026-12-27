"""Cross-platform Menu Bar (macOS) and System Tray (Windows) UI."""

from __future__ import annotations

import sys
from typing import Callable

import pystray
from PIL import Image, ImageDraw

from clippy import __version__
from clippy.core.config import ClippyConfig
from clippy.core.slots import SlotManager
from clippy.platform import PlatformBackend


def _create_tray_icon() -> Image.Image:
    """Draw a crisp stacked-clipboard icon (64x64) for the menu bar / tray."""
    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    fg = (255, 255, 255, 255) if sys.platform == "darwin" else (30, 30, 36, 255)
    accent = (255, 255, 255, 190) if sys.platform == "darwin" else (79, 134, 247, 255)

    # Back stacked card (representing multiple slots)
    draw.rounded_rectangle([18, 8, 54, 48], radius=7, outline=accent, width=4)
    # Front clipboard body
    draw.rounded_rectangle([10, 16, 46, 56], radius=7, fill=(0, 0, 0, 0), outline=fg, width=4)
    # Top clipboard clip
    draw.rounded_rectangle([20, 11, 36, 21], radius=3, fill=fg)
    # Slot indicator bars inside the front card
    draw.line([18, 30, 38, 30], fill=fg, width=3)
    draw.line([18, 39, 34, 39], fill=fg, width=3)
    draw.line([18, 48, 30, 48], fill=fg, width=3)

    return img


class ClippyTrayApp:
    """Manages the Menu Bar / System Tray icon and dynamic slot menu."""

    def __init__(
        self,
        backend: PlatformBackend,
        slots: SlotManager,
        config: ClippyConfig,
        on_copy_slot_to_main: Callable[[int], None],
        on_quit: Callable[[], None],
    ) -> None:
        self._backend = backend
        self._slots = slots
        self._config = config
        self._on_copy_slot_to_main = on_copy_slot_to_main
        self._on_quit = on_quit

        self._icon = pystray.Icon(
            name="Clippy",
            icon=_create_tray_icon(),
            title="Clippy — Multi-Slot Clipboard",
            menu=self._build_menu(),
        )
        self._slots.add_listener(self.refresh_menu)

    def _make_slot_copy_action(self, slot_num: int):
        def _action(_icon, _item):
            self._on_copy_slot_to_main(slot_num)

        return _action

    def _make_slot_clear_action(self, slot_num: int):
        def _action(_icon, _item):
            self._slots.clear_slot(slot_num)

        return _action

    def _toggle_chord_mode(self, _icon, _item) -> None:
        self._config.chord_mode = not self._config.chord_mode
        self._config.save()
        self.refresh_menu()

    def _toggle_direct_mode(self, _icon, _item) -> None:
        self._config.direct_mode = not self._config.direct_mode
        self._config.save()
        self.refresh_menu()

    def _toggle_restore_clipboard(self, _icon, _item) -> None:
        self._config.restore_clipboard = not self._config.restore_clipboard
        self._config.save()
        self.refresh_menu()

    def _clear_all(self, _icon, _item) -> None:
        self._slots.clear_all()
        self._backend.show_toast("Clippy", "Cleared all slots")

    def _open_permissions(self, _icon, _item) -> None:
        self._backend.open_permission_settings()

    def _quit(self, _icon, _item) -> None:
        self._on_quit()
        self._icon.stop()

    def _build_menu(self) -> pystray.Menu:
        items: list = [
            pystray.MenuItem(f"Clippy v{__version__}", None, enabled=False),
        ]

        if not self._backend.has_permission:
            items.append(
                pystray.MenuItem(
                    "⚠️ Grant Accessibility Permission…",
                    self._open_permissions,
                )
            )

        items.append(pystray.Menu.SEPARATOR)

        previews = self._slots.get_all_previews()
        for slot_num in range(1, SlotManager.NUM_SLOTS + 1):
            preview = previews[slot_num]
            if preview is None:
                items.append(
                    pystray.MenuItem(f"[{slot_num}]  (empty)", None, enabled=False)
                )
            else:
                submenu = pystray.Menu(
                    pystray.MenuItem(
                        "Copy to Main Clipboard",
                        self._make_slot_copy_action(slot_num),
                        default=True,
                    ),
                    pystray.MenuItem(
                        f"Clear Slot {slot_num}",
                        self._make_slot_clear_action(slot_num),
                    ),
                )
                items.append(pystray.MenuItem(f"[{slot_num}]  {preview}", submenu))

        labels = self._backend.shortcut_labels
        items.extend(
            [
                pystray.Menu.SEPARATOR,
                pystray.MenuItem(
                    labels["chord"],
                    self._toggle_chord_mode,
                    checked=lambda _item: self._config.chord_mode,
                ),
                pystray.MenuItem(
                    labels["direct"],
                    self._toggle_direct_mode,
                    checked=lambda _item: self._config.direct_mode,
                ),
                pystray.MenuItem(
                    "Restore Main Clipboard After Paste",
                    self._toggle_restore_clipboard,
                    checked=lambda _item: self._config.restore_clipboard,
                ),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Clear All Slots", self._clear_all),
                pystray.MenuItem("Quit Clippy", self._quit),
            ]
        )
        return pystray.Menu(*items)

    def _apply_menu_update(self) -> None:
        try:
            self._icon.menu = self._build_menu()
            self._icon.update_menu()
        except Exception:
            pass

    def refresh_menu(self) -> None:
        if sys.platform == "darwin":
            try:
                from PyObjCTools import AppHelper

                AppHelper.callAfter(self._apply_menu_update)
                return
            except Exception:
                pass
        self._apply_menu_update()

    def run(self, on_ready: Callable[[], None] | None = None) -> None:
        def _setup(icon) -> None:
            icon.visible = True
            if sys.platform == "darwin":
                _use_darwin_template_image(icon)
            if on_ready is not None:
                on_ready()

        self._icon.run(setup=_setup)


def _use_darwin_template_image(icon) -> None:
    """Let macOS tint the menu bar icon for light and dark menu bars.

    pystray does not mark its generated NSImage as a template image, so the
    icon is rendered as-is. Without this, the white icon is hard to see on a
    light menu bar.
    """
    try:
        from PyObjCTools import AppHelper
    except Exception:
        return

    def _apply() -> None:
        try:
            image = getattr(icon, "_icon_image", None)
            if image is None:
                return
            image.setTemplate_(True)
            icon._status_item.button().setImage_(image)
        except Exception:
            pass

    try:
        AppHelper.callAfter(_apply)
    except Exception:
        pass

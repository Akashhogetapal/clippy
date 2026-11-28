"""macOS native backend using CoreGraphics CGEventTap and AppKit NSPasteboard."""

from __future__ import annotations

import ctypes
import subprocess
import threading
import time
from typing import Callable, Optional

import objc
from AppKit import (
    NSBackingStoreBuffered,
    NSColor,
    NSFont,
    NSMakeRect,
    NSPanel,
    NSPasteboard,
    NSPasteboardItem,
    NSPasteboardTypeFileURL,
    NSPasteboardTypePNG,
    NSPasteboardTypeString,
    NSPasteboardTypeTIFF,
    NSScreen,
    NSTextField,
    NSVisualEffectBlendingModeBehindWindow,
    NSVisualEffectMaterialHUDWindow,
    NSVisualEffectStateActive,
    NSVisualEffectView,
    NSWindowCollectionBehaviorCanJoinAllSpaces,
    NSWindowCollectionBehaviorFullScreenAuxiliary,
    NSWindowStyleMaskBorderless,
    NSWindowStyleMaskNonactivatingPanel,
)
from Foundation import NSData, NSTimer
from PyObjCTools import AppHelper
import Quartz

from clippy.core.slots import SlotItem, make_preview
from clippy.core.state_machine import KeyEvent
from . import PlatformBackend

# Magic tag stamped onto synthetic CGEvents ("CLPY") so our own tap ignores them
SYNTHETIC_TAG = 0x434C5059

# macOS virtual keycodes (Carbon HIToolbox / Events.h)
MAC_KEYCODE_MAP: dict[int, str] = {
    8: "c",
    9: "v",
    18: "1",
    19: "2",
    20: "3",
    21: "4",
    23: "5",
    22: "6",
    26: "7",
    28: "8",
    25: "9",
    # Numpad 1..9
    83: "1",
    84: "2",
    85: "3",
    86: "4",
    87: "5",
    88: "6",
    89: "7",
    91: "8",
    92: "9",
}

KEYCODE_C = 8
KEYCODE_V = 9

# Load ApplicationServices for reliable AXIsProcessTrusted() check
_app_services = ctypes.cdll.LoadLibrary(
    "/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices"
)
_app_services.AXIsProcessTrusted.restype = ctypes.c_bool


class _HUDController:
    """Floating glassy macOS HUD pill that never steals focus."""

    def __init__(self) -> None:
        self._panel = None
        self._label = None
        self._hide_timer = None

    def show(self, message: str) -> None:
        try:
            AppHelper.callAfter(self._show_on_main, message)
        except Exception:
            pass

    def _show_on_main(self, message: str) -> None:
        try:
            screen = NSScreen.mainScreen()
            if screen is None:
                return
            frame = screen.visibleFrame()
            width = min(max(len(message) * 8 + 44, 180), 420)
            height = 40
            x = frame.origin.x + (frame.size.width - width) / 2.0
            y = frame.origin.y + 56.0

            if self._panel is None:
                style = NSWindowStyleMaskBorderless | NSWindowStyleMaskNonactivatingPanel
                panel = NSPanel.alloc().initWithContentRect_styleMask_backing_defer_(
                    NSMakeRect(x, y, width, height),
                    style,
                    NSBackingStoreBuffered,
                    False,
                )
                panel.setOpaque_(False)
                panel.setBackgroundColor_(NSColor.clearColor())
                panel.setHasShadow_(True)
                panel.setIgnoresMouseEvents_(True)
                panel.setLevel_(Quartz.kCGStatusWindowLevel)
                panel.setCollectionBehavior_(
                    NSWindowCollectionBehaviorCanJoinAllSpaces
                    | NSWindowCollectionBehaviorFullScreenAuxiliary
                )

                fx = NSVisualEffectView.alloc().initWithFrame_(NSMakeRect(0, 0, width, height))
                fx.setMaterial_(NSVisualEffectMaterialHUDWindow)
                fx.setBlendingMode_(NSVisualEffectBlendingModeBehindWindow)
                fx.setState_(NSVisualEffectStateActive)
                fx.setWantsLayer_(True)
                fx.layer().setCornerRadius_(12.0)
                fx.layer().setMasksToBounds_(True)

                label = NSTextField.labelWithString_(message)
                label.setFrame_(NSMakeRect(16, 10, width - 32, 20))
                label.setTextColor_(NSColor.whiteColor())
                label.setFont_(NSFont.systemFontOfSize_weight_(13.0, 0.23))
                label.setAlignment_(1)  # NSTextAlignmentCenter
                fx.addSubview_(label)

                panel.setContentView_(fx)
                self._panel = panel
                self._label = label
            else:
                self._panel.setFrame_display_(NSMakeRect(x, y, width, height), True)
                content = self._panel.contentView()
                content.setFrame_(NSMakeRect(0, 0, width, height))
                self._label.setFrame_(NSMakeRect(16, 10, width - 32, 20))
                self._label.setStringValue_(message)

            self._panel.setAlphaValue_(1.0)
            self._panel.orderFrontRegardless()

            if self._hide_timer is not None:
                self._hide_timer.invalidate()
            self._hide_timer = NSTimer.scheduledTimerWithTimeInterval_repeats_block_(
                1.25,
                False,
                lambda _t: self._panel.orderOut_(None) if self._panel else None,
            )
        except Exception:
            pass


class MacOSBackend(PlatformBackend):
    """Native macOS implementation using CGEventTap and NSPasteboard."""

    def __init__(self) -> None:
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._runloop = None
        self._tap = None
        self._has_permission: bool = bool(_app_services.AXIsProcessTrusted())
        self._hud = _HUDController()

    @property
    def os_name(self) -> str:
        return "macOS"

    @property
    def shortcut_labels(self) -> dict[str, str]:
        return {
            "chord": "Chord Mode (⌘C+1..9 / ⌘V+1..9)",
            "direct": "Direct Mode (⌘⌃1..9 Copy / ⌘⌥1..9 Paste)",
        }

    @property
    def has_permission(self) -> bool:
        return self._has_permission

    def open_permission_settings(self) -> None:
        subprocess.Popen(
            [
                "open",
                "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility",
            ]
        )

    def start_hook(
        self,
        on_event: Callable[[KeyEvent], bool],
        on_permission_change: Optional[Callable[[bool], None]] = None,
    ) -> None:
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._hook_loop,
            args=(on_event, on_permission_change),
            daemon=True,
            name="Clippy-CGEventTap",
        )
        self._thread.start()

    def _hook_loop(
        self,
        on_event: Callable[[KeyEvent], bool],
        on_permission_change: Optional[Callable[[bool], None]],
    ) -> None:
        # Wait until Accessibility permission is granted (auto-recovers with no restart)
        while not self._stop_event.is_set():
            trusted = bool(_app_services.AXIsProcessTrusted())
            if trusted != self._has_permission:
                self._has_permission = trusted
                if on_permission_change:
                    on_permission_change(trusted)
            if trusted:
                break
            time.sleep(1.2)

        if self._stop_event.is_set():
            return

        event_mask = (
            Quartz.CGEventMaskBit(Quartz.kCGEventKeyDown)
            | Quartz.CGEventMaskBit(Quartz.kCGEventKeyUp)
            | Quartz.CGEventMaskBit(Quartz.kCGEventFlagsChanged)
        )

        def callback(proxy, event_type, event, refcon):
            # Re-enable tap if macOS temporarily disabled it due to timeout
            if event_type in (
                Quartz.kCGEventTapDisabledByTimeout,
                Quartz.kCGEventTapDisabledByUserInput,
            ):
                if self._tap is not None:
                    Quartz.CGEventTapEnable(self._tap, True)
                return event

            # Ignore Clippy's own synthetic Cmd+C / Cmd+V events
            if (
                Quartz.CGEventGetIntegerValueField(event, Quartz.kCGEventSourceUserData)
                == SYNTHETIC_TAG
            ):
                return event

            flags = Quartz.CGEventGetFlags(event)
            primary = bool(flags & Quartz.kCGEventFlagMaskCommand)
            secondary = bool(flags & Quartz.kCGEventFlagMaskControl)
            alt = bool(flags & Quartz.kCGEventFlagMaskAlternate)
            shift = bool(flags & Quartz.kCGEventFlagMaskShift)

            if event_type == Quartz.kCGEventFlagsChanged:
                key_event = KeyEvent(
                    kind="flags_changed",
                    key=None,
                    primary=primary,
                    secondary=secondary,
                    alt=alt,
                    shift=shift,
                )
            else:
                keycode = int(
                    Quartz.CGEventGetIntegerValueField(
                        event, Quartz.kCGKeyboardEventKeycode
                    )
                )
                is_repeat = bool(
                    Quartz.CGEventGetIntegerValueField(
                        event, Quartz.kCGKeyboardEventAutorepeat
                    )
                )
                key_event = KeyEvent(
                    kind="key_down" if event_type == Quartz.kCGEventKeyDown else "key_up",
                    key=MAC_KEYCODE_MAP.get(keycode),
                    primary=primary,
                    secondary=secondary,
                    alt=alt,
                    shift=shift,
                    is_repeat=is_repeat,
                )

            try:
                should_swallow = on_event(key_event)
            except Exception:
                should_swallow = False

            return None if should_swallow else event

        tap = Quartz.CGEventTapCreate(
            Quartz.kCGSessionEventTap,
            Quartz.kCGHeadInsertEventTap,
            Quartz.kCGEventTapOptionDefault,
            event_mask,
            callback,
            None,
        )
        if tap is None:
            self._has_permission = False
            if on_permission_change:
                on_permission_change(False)
            return

        self._tap = tap
        self._has_permission = True
        if on_permission_change:
            on_permission_change(True)

        source = Quartz.CFMachPortCreateRunLoopSource(None, tap, 0)
        self._runloop = Quartz.CFRunLoopGetCurrent()
        Quartz.CFRunLoopAddSource(self._runloop, source, Quartz.kCFRunLoopCommonModes)
        Quartz.CGEventTapEnable(tap, True)
        Quartz.CFRunLoopRun()

    def stop_hook(self) -> None:
        self._stop_event.set()
        if self._tap is not None:
            try:
                Quartz.CGEventTapEnable(self._tap, False)
            except Exception:
                pass
        if self._runloop is not None:
            try:
                Quartz.CFRunLoopStop(self._runloop)
            except Exception:
                pass

    def get_clipboard_sequence(self) -> int:
        with objc.autorelease_pool():
            pb = NSPasteboard.generalPasteboard()
            return int(pb.changeCount()) if pb is not None else 0

    def snapshot_clipboard(self) -> Optional[SlotItem]:
        with objc.autorelease_pool():
            pb = NSPasteboard.generalPasteboard()
            if pb is None:
                return None
            items = pb.pasteboardItems()
            if not items:
                return None

            serialized_items: list[dict[str, bytes]] = []
            text_preview: Optional[str] = None
            has_image = False
            has_file = False

            for pb_item in items:
                type_map: dict[str, bytes] = {}
                for uti in pb_item.types():
                    data = pb_item.dataForType_(uti)
                    if data is not None:
                        type_map[str(uti)] = bytes(data)
                if type_map:
                    serialized_items.append(type_map)
                    if text_preview is None and str(NSPasteboardTypeString) in type_map:
                        try:
                            text_preview = type_map[str(NSPasteboardTypeString)].decode(
                                "utf-8", errors="replace"
                            )
                        except Exception:
                            pass
                    if (
                        str(NSPasteboardTypePNG) in type_map
                        or str(NSPasteboardTypeTIFF) in type_map
                    ):
                        has_image = True
                    if str(NSPasteboardTypeFileURL) in type_map:
                        has_file = True

            if not serialized_items:
                return None

            fallback = "Image" if has_image else ("File(s)" if has_file else "Clipboard Data")
            return SlotItem(
                payload=serialized_items,
                preview=make_preview(text_preview, fallback=fallback),
            )

    def write_clipboard(self, item: SlotItem) -> None:
        with objc.autorelease_pool():
            pb = NSPasteboard.generalPasteboard()
            if pb is None:
                return
            pb.clearContents()
            ns_items = []
            for type_map in item.payload:
                ns_item = NSPasteboardItem.alloc().init()
                for uti, raw_bytes in type_map.items():
                    ns_data = NSData.dataWithBytes_length_(raw_bytes, len(raw_bytes))
                    ns_item.setData_forType_(ns_data, uti)
                ns_items.append(ns_item)
            if ns_items:
                pb.writeObjects_(ns_items)

    def _emit_cmd_key(self, keycode: int) -> None:
        src = Quartz.CGEventSourceCreate(Quartz.kCGEventSourceStateHIDSystemState)
        down = Quartz.CGEventCreateKeyboardEvent(src, keycode, True)
        up = Quartz.CGEventCreateKeyboardEvent(src, keycode, False)
        Quartz.CGEventSetFlags(down, Quartz.kCGEventFlagMaskCommand)
        Quartz.CGEventSetFlags(up, Quartz.kCGEventFlagMaskCommand)
        Quartz.CGEventSetIntegerValueField(
            down, Quartz.kCGEventSourceUserData, SYNTHETIC_TAG
        )
        Quartz.CGEventSetIntegerValueField(
            up, Quartz.kCGEventSourceUserData, SYNTHETIC_TAG
        )
        Quartz.CGEventPost(Quartz.kCGAnnotatedSessionEventTap, down)
        time.sleep(0.012)
        Quartz.CGEventPost(Quartz.kCGAnnotatedSessionEventTap, up)

    def synthesize_copy(self) -> None:
        self._emit_cmd_key(KEYCODE_C)

    def synthesize_paste(self) -> None:
        self._emit_cmd_key(KEYCODE_V)

    def show_toast(self, title: str, subtitle: str = "") -> None:
        msg = f"{title}  •  {subtitle}" if subtitle else title
        self._hud.show(msg)

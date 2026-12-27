"""Windows native backend using Win32 SetWindowsHookExW, SendInput, and Clipboard API.

Uses only Python's built-in ctypes (zero extra Windows-only dependencies).
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import threading
import time
from typing import Callable, Optional

from clippy.core.slots import SlotItem, make_preview
from clippy.core.state_machine import KeyEvent
from . import PlatformBackend

# Magic tag stamped onto synthetic SendInput events ("CLPY") so our hook ignores them
SYNTHETIC_TAG = 0x434C5059

WH_KEYBOARD_LL = 13
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105
WM_QUIT = 0x0012

VK_SHIFT = 0x10
VK_CONTROL = 0x11
VK_MENU = 0x12  # Alt
VK_C = 0x43
VK_V = 0x56

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002

CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002

WIN_VK_MAP: dict[int, str] = {
    0x43: "c",
    0x56: "v",
    0x31: "1",
    0x32: "2",
    0x33: "3",
    0x34: "4",
    0x35: "5",
    0x36: "6",
    0x37: "7",
    0x38: "8",
    0x39: "9",
    # Numpad 1..9
    0x61: "1",
    0x62: "2",
    0x63: "3",
    0x64: "4",
    0x65: "5",
    0x66: "6",
    0x67: "7",
    0x68: "8",
    0x69: "9",
}

ULONG_PTR = ctypes.c_uint64 if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_uint32
# LONG_PTR / LRESULT (pointer-sized signed integer)
LRESULT = ctypes.c_ssize_t


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", wintypes.DWORD),
        ("scanCode", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class _INPUT_UNION(ctypes.Union):
    # MOUSEINPUT must be present so INPUT keeps the same size as the Win32
    # definition (40 bytes on 64-bit, 28 bytes on 32-bit). SendInput rejects
    # the call if cbSize does not match sizeof(INPUT).
    _fields_ = [
        ("mi", MOUSEINPUT),
        ("ki", KEYBDINPUT),
        ("hi", HARDWAREINPUT),
    ]


class INPUT(ctypes.Structure):
    _fields_ = [
        ("type", wintypes.DWORD),
        ("union", _INPUT_UNION),
    ]


HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)


class WindowsBackend(PlatformBackend):
    """Native Windows implementation using Win32 low-level keyboard hook & clipboard."""

    def __init__(self) -> None:
        self._user32 = ctypes.windll.user32
        self._kernel32 = ctypes.windll.kernel32
        self._configure_ctypes()
        self._hook_id = None
        self._hook_proc = None  # Keep strong reference so GC never frees the callback
        self._thread: Optional[threading.Thread] = None
        self._thread_id: Optional[int] = None

    def _configure_ctypes(self) -> None:
        # Explicit signatures are required on 64-bit Python: without them ctypes
        # truncates Python ints (handles, pointers) to 32-bit C ints.
        self._user32.SetWindowsHookExW.argtypes = [
            ctypes.c_int,
            HOOKPROC,
            wintypes.HINSTANCE,
            wintypes.DWORD,
        ]
        self._user32.SetWindowsHookExW.restype = wintypes.HHOOK
        self._user32.CallNextHookEx.argtypes = [
            wintypes.HHOOK,
            ctypes.c_int,
            wintypes.WPARAM,
            wintypes.LPARAM,
        ]
        self._user32.CallNextHookEx.restype = LRESULT
        self._user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
        self._user32.UnhookWindowsHookEx.restype = wintypes.BOOL
        self._user32.GetMessageW.argtypes = [
            ctypes.POINTER(wintypes.MSG),
            wintypes.HWND,
            wintypes.UINT,
            wintypes.UINT,
        ]
        self._user32.GetMessageW.restype = wintypes.BOOL
        self._user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
        self._user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
        self._user32.PostThreadMessageW.argtypes = [
            wintypes.DWORD,
            wintypes.UINT,
            wintypes.WPARAM,
            wintypes.LPARAM,
        ]
        self._user32.PostThreadMessageW.restype = wintypes.BOOL

        self._user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
        self._user32.GetAsyncKeyState.restype = ctypes.c_short
        self._user32.SendInput.argtypes = [
            wintypes.UINT,
            ctypes.POINTER(INPUT),
            ctypes.c_int,
        ]
        self._user32.SendInput.restype = wintypes.UINT

        self._user32.OpenClipboard.argtypes = [wintypes.HWND]
        self._user32.OpenClipboard.restype = wintypes.BOOL
        self._user32.CloseClipboard.argtypes = []
        self._user32.CloseClipboard.restype = wintypes.BOOL
        self._user32.EmptyClipboard.argtypes = []
        self._user32.EmptyClipboard.restype = wintypes.BOOL
        self._user32.GetClipboardData.argtypes = [wintypes.UINT]
        self._user32.GetClipboardData.restype = wintypes.HANDLE
        self._user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
        self._user32.SetClipboardData.restype = wintypes.HANDLE
        self._user32.GetClipboardSequenceNumber.argtypes = []
        self._user32.GetClipboardSequenceNumber.restype = wintypes.DWORD

        self._kernel32.GetCurrentThreadId.argtypes = []
        self._kernel32.GetCurrentThreadId.restype = wintypes.DWORD
        self._kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
        self._kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
        self._kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
        self._kernel32.GlobalLock.restype = ctypes.c_void_p
        self._kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
        self._kernel32.GlobalUnlock.restype = wintypes.BOOL
        self._kernel32.GlobalFree.argtypes = [wintypes.HGLOBAL]
        self._kernel32.GlobalFree.restype = wintypes.HGLOBAL

    @property
    def os_name(self) -> str:
        return "Windows"

    @property
    def shortcut_labels(self) -> dict[str, str]:
        return {
            "chord": "Chord Mode (Ctrl+C+1..9 / Ctrl+V+1..9)",
            "direct": "Direct Mode (Ctrl+Shift+1..9 Copy / Ctrl+Alt+1..9 Paste)",
        }

    def _is_key_down(self, vk: int) -> bool:
        return bool(self._user32.GetAsyncKeyState(vk) & 0x8000)

    def start_hook(
        self,
        on_event: Callable[[KeyEvent], bool],
        on_permission_change: Optional[Callable[[bool], None]] = None,
    ) -> None:
        self._thread = threading.Thread(
            target=self._hook_loop,
            args=(on_event,),
            daemon=True,
            name="Clippy-Win32Hook",
        )
        self._thread.start()

    def _hook_loop(self, on_event: Callable[[KeyEvent], bool]) -> None:
        self._thread_id = self._kernel32.GetCurrentThreadId()

        def low_level_handler(n_code: int, w_param: int, l_param: int) -> int:
            if n_code >= 0:
                kb = ctypes.cast(l_param, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                if kb.dwExtraInfo == SYNTHETIC_TAG:
                    return self._user32.CallNextHookEx(self._hook_id, n_code, w_param, l_param)

                is_down = w_param in (WM_KEYDOWN, WM_SYSKEYDOWN)
                is_up = w_param in (WM_KEYUP, WM_SYSKEYUP)
                if is_down or is_up:
                    ctrl = self._is_key_down(VK_CONTROL)
                    shift = self._is_key_down(VK_SHIFT)
                    alt = self._is_key_down(VK_MENU)

                    # Account for the key currently transitioning
                    if kb.vkCode in (VK_CONTROL, 0xA2, 0xA3):
                        ctrl = is_down
                    elif kb.vkCode in (VK_SHIFT, 0xA0, 0xA1):
                        shift = is_down
                    elif kb.vkCode in (VK_MENU, 0xA4, 0xA5):
                        alt = is_down

                    key_event = KeyEvent(
                        kind="key_down" if is_down else "key_up",
                        key=WIN_VK_MAP.get(int(kb.vkCode)),
                        primary=ctrl,
                        secondary=shift,
                        alt=alt,
                        shift=shift,
                    )
                    try:
                        if on_event(key_event):
                            return 1  # Swallow event
                    except Exception:
                        pass

            return self._user32.CallNextHookEx(self._hook_id, n_code, w_param, l_param)

        self._hook_proc = HOOKPROC(low_level_handler)
        self._hook_id = self._user32.SetWindowsHookExW(
            WH_KEYBOARD_LL, self._hook_proc, None, 0
        )
        if not self._hook_id:
            return

        msg = wintypes.MSG()
        while self._user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            self._user32.TranslateMessage(ctypes.byref(msg))
            self._user32.DispatchMessageW(ctypes.byref(msg))

        self._user32.UnhookWindowsHookEx(self._hook_id)
        self._hook_id = None

    def stop_hook(self) -> None:
        if self._thread_id is not None:
            self._user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)

    def get_clipboard_sequence(self) -> int:
        return int(self._user32.GetClipboardSequenceNumber())

    def snapshot_clipboard(self) -> Optional[SlotItem]:
        for _ in range(5):
            if self._user32.OpenClipboard(None):
                try:
                    handle = self._user32.GetClipboardData(CF_UNICODETEXT)
                    if not handle:
                        return None
                    ptr = self._kernel32.GlobalLock(handle)
                    if not ptr:
                        return None
                    try:
                        text = ctypes.wstring_at(ptr)
                    finally:
                        self._kernel32.GlobalUnlock(handle)
                    return SlotItem(payload=text, preview=make_preview(text))
                finally:
                    self._user32.CloseClipboard()
            time.sleep(0.015)
        return None

    def write_clipboard(self, item: SlotItem) -> None:
        text = str(item.payload)
        encoded = (text + "\0").encode("utf-16-le")
        for _ in range(5):
            if self._user32.OpenClipboard(None):
                try:
                    if not self._user32.EmptyClipboard():
                        return
                    h_mem = self._kernel32.GlobalAlloc(GMEM_MOVEABLE, len(encoded))
                    if not h_mem:
                        return
                    ptr = self._kernel32.GlobalLock(h_mem)
                    if not ptr:
                        self._kernel32.GlobalFree(h_mem)
                        return
                    ctypes.memmove(ptr, encoded, len(encoded))
                    self._kernel32.GlobalUnlock(h_mem)
                    # On success the system owns h_mem; on failure we must free it.
                    if not self._user32.SetClipboardData(CF_UNICODETEXT, h_mem):
                        self._kernel32.GlobalFree(h_mem)
                    return
                finally:
                    self._user32.CloseClipboard()
            time.sleep(0.015)

    def _send_vk(self, vk: int, key_up: bool = False) -> None:
        flags = KEYEVENTF_KEYUP if key_up else 0
        inp = INPUT(
            type=INPUT_KEYBOARD,
            union=_INPUT_UNION(
                ki=KEYBDINPUT(
                    wVk=vk,
                    wScan=0,
                    dwFlags=flags,
                    time=0,
                    dwExtraInfo=SYNTHETIC_TAG,
                )
            ),
        )
        self._user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))

    def _emit_ctrl_key(self, vk: int) -> None:
        # Release Alt/Shift momentarily if user is holding them from Direct Mode
        if self._is_key_down(VK_MENU):
            self._send_vk(VK_MENU, key_up=True)
        if self._is_key_down(VK_SHIFT):
            self._send_vk(VK_SHIFT, key_up=True)
        self._send_vk(VK_CONTROL, key_up=False)
        self._send_vk(vk, key_up=False)
        time.sleep(0.012)
        self._send_vk(vk, key_up=True)
        self._send_vk(VK_CONTROL, key_up=True)

    def synthesize_copy(self) -> None:
        self._emit_ctrl_key(VK_C)

    def synthesize_paste(self) -> None:
        self._emit_ctrl_key(VK_V)

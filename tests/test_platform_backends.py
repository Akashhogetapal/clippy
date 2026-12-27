"""Platform-specific smoke tests (skipped on other operating systems).

These mostly guard against import/definition errors in the native backends,
which are hard to catch from the core unit tests alone.
"""

from __future__ import annotations

import ctypes
import sys
import unittest

from clippy.core.state_machine import DIGIT_KEYS


class TestPlatformModule(unittest.TestCase):
    def test_unsupported_platform_raises(self) -> None:
        if sys.platform in ("darwin", "win32"):
            self.skipTest("Only meaningful on unsupported platforms")
        from clippy.platform import get_platform_backend

        with self.assertRaises(RuntimeError):
            get_platform_backend()


@unittest.skipUnless(sys.platform == "darwin", "macOS only")
class TestMacOSBackend(unittest.TestCase):
    def test_module_definitions(self) -> None:
        from clippy.platform import macos

        mapped = set(macos.MAC_KEYCODE_MAP.values())
        self.assertTrue({"c", "v"} | set(DIGIT_KEYS) <= mapped)

        backend = macos.MacOSBackend()
        self.assertEqual(backend.os_name, "macOS")
        self.assertIn("chord", backend.shortcut_labels)
        self.assertIn("direct", backend.shortcut_labels)

    def test_synthetic_tag_is_distinct(self) -> None:
        from clippy.platform import macos

        self.assertEqual(macos.SYNTHETIC_TAG, 0x434C5059)


@unittest.skipUnless(sys.platform == "win32", "Windows only")
class TestWindowsBackend(unittest.TestCase):
    def test_input_struct_matches_win32_layout(self) -> None:
        from clippy.platform import windows

        expected_size = 40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28
        self.assertEqual(ctypes.sizeof(windows.INPUT), expected_size)
        self.assertEqual(
            ctypes.sizeof(windows.KEYBDINPUT),
            24 if ctypes.sizeof(ctypes.c_void_p) == 8 else 16,
        )

    def test_module_definitions_and_init(self) -> None:
        from clippy.platform import windows

        mapped = set(windows.WIN_VK_MAP.values())
        self.assertTrue({"c", "v"} | set(DIGIT_KEYS) <= mapped)

        backend = windows.WindowsBackend()
        self.assertEqual(backend.os_name, "Windows")
        self.assertIn("chord", backend.shortcut_labels)
        self.assertIn("direct", backend.shortcut_labels)


if __name__ == "__main__":
    unittest.main()

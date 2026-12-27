"""Unit tests for ClippyConfig persistence."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from clippy.core import config as config_module
from clippy.core.config import ClippyConfig


class TestClippyConfig(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        tmp_path = Path(self._tmp.name)
        self.config_file = tmp_path / "config.json"
        patcher_dir = mock.patch.object(config_module, "CONFIG_DIR", tmp_path)
        patcher_file = mock.patch.object(config_module, "CONFIG_FILE", self.config_file)
        patcher_dir.start()
        patcher_file.start()
        self.addCleanup(patcher_dir.stop)
        self.addCleanup(patcher_file.stop)

    def test_defaults_when_file_missing(self) -> None:
        cfg = ClippyConfig.load()
        self.assertTrue(cfg.chord_mode)
        self.assertTrue(cfg.direct_mode)
        self.assertTrue(cfg.restore_clipboard)
        self.assertEqual(cfg.chord_window_ms, 1200)
        self.assertEqual(cfg.paste_hold_ms, 1200)

    def test_save_and_load_round_trip(self) -> None:
        cfg = ClippyConfig(
            chord_mode=False,
            direct_mode=True,
            restore_clipboard=False,
            chord_window_ms=900,
            paste_hold_ms=700,
        )
        cfg.save()
        self.assertTrue(self.config_file.exists())

        loaded = ClippyConfig.load()
        self.assertEqual(loaded, cfg)

    def test_unknown_keys_are_ignored(self) -> None:
        self.config_file.write_text(
            json.dumps({"chord_mode": False, "some_future_option": 123}),
            encoding="utf-8",
        )
        loaded = ClippyConfig.load()
        self.assertFalse(loaded.chord_mode)
        self.assertTrue(loaded.direct_mode)

    def test_corrupt_or_non_object_file_falls_back_to_defaults(self) -> None:
        self.config_file.write_text("{not valid json", encoding="utf-8")
        self.assertEqual(ClippyConfig.load(), ClippyConfig())

        self.config_file.write_text("[1, 2, 3]", encoding="utf-8")
        self.assertEqual(ClippyConfig.load(), ClippyConfig())


if __name__ == "__main__":
    unittest.main()

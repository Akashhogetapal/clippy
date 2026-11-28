"""Persistent user configuration for Clippy."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

CONFIG_DIR = Path.home() / ".clippy"
CONFIG_FILE = CONFIG_DIR / "config.json"


@dataclass
class ClippyConfig:
    """User-configurable settings persisted to ~/.clippy/config.json."""

    chord_mode: bool = True         # Cmd/Ctrl + C + 1..9  and  Cmd/Ctrl + V + 1..9
    direct_mode: bool = True        # Mac: Cmd+Ctrl / Cmd+Opt + 1..9 | Win: Ctrl+Shift / Ctrl+Alt + 1..9
    restore_clipboard: bool = True  # Restore main clipboard after pasting a slot
    chord_window_ms: int = 1200     # Window while holding Cmd/Ctrl after C to press 1..9
    paste_hold_ms: int = 1200       # Window while holding Cmd/Ctrl after V to press 1..9 (normal tap flushes on release)

    @classmethod
    def load(cls) -> "ClippyConfig":
        if CONFIG_FILE.exists():
            try:
                raw = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
                valid_fields = set(cls.__dataclass_fields__.keys())
                filtered = {k: v for k, v in raw.items() if k in valid_fields}
                return cls(**filtered)
            except Exception:
                return cls()
        return cls()

    def save(self) -> None:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_FILE.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")

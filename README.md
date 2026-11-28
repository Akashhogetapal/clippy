# Clippy

A lightweight, cross-platform **9-slot clipboard manager** for **macOS** and **Windows**.

Instead of only holding one copied item at a time, Clippy gives you **9 numbered slots (`1`–`9`)** you can copy into and paste from instantly — while keeping your normal copy/paste untouched.

---

## Shortcuts

Both modes are enabled by default and can be toggled anytime from the Menu Bar (macOS) or System Tray (Windows):

| Action | macOS (Chord Mode) | macOS (Direct Mode) | Windows (Chord Mode) | Windows (Direct Mode) |
|---|---|---|---|---|
| **Copy to Slot `1–9`** | Hold `⌘`, tap `C` then `1..9` | `⌘ + ⌃ + 1..9` | Hold `Ctrl`, tap `C` then `1..9` | `Ctrl + Shift + 1..9` |
| **Paste Slot `1–9`** | Hold `⌘`, tap `V` then `1..9` | `⌘ + ⌥ + 1..9` | Hold `Ctrl`, tap `V` then `1..9` | `Ctrl + Alt + 1..9` |

- **Chord Mode tip:** Keep holding `⌘` (or `Ctrl`) after pressing `C` or `V` — you have **1.2 seconds** to tap `1`–`9`. Normal quick `⌘C` / `⌘V` taps still work instantaneously.
- **Main clipboard preserved:** After pasting a slot, Clippy automatically restores your regular clipboard (toggleable in the menu).
- **Rich content (macOS):** Preserves text, images, rich text, and copied files.

---

## Installation

Download the latest installer from the [Releases](https://github.com/Akashhogetapal/clippy/releases/latest) page.

### macOS (`Clippy-macOS.dmg`)
1. Open **`Clippy-macOS.dmg`** and drag **Clippy** into **Applications**.
2. **First launch (unsigned app):**
   - Double-click **Clippy** in Applications → click **Done** on the Apple verification popup.
   - Open **System Settings → Privacy & Security** → scroll down to **Security** → click **Open Anyway**.
   - *(Or run `xattr -cr /Applications/Clippy.app` in Terminal once.)*
3. **Grant keyboard permission:** Click the **Clippy** icon in the top Menu Bar → **Grant Accessibility Permission…** → enable **Clippy** under **Accessibility** *(or **Device Control and Data Access** on newer macOS)*.
   - *Tip: When updating to a newer version, remove (`−`) the old Clippy entry in that list and re-add (`+`) the new `/Applications/Clippy.app`.*

### Windows (`Clippy-Windows.exe`)
1. Download **`Clippy-Windows.exe`** and double-click it.
2. If Windows SmartScreen appears (unsigned app), click **More info → Run anyway**.
3. Look for the **Clippy** icon in the Windows system tray (bottom-right).

---

## How It Works

- **macOS:** Uses CoreGraphics `CGEventTap` (global keyboard hook), AppKit `NSPasteboard` (multi-type clipboard), and a non-activating floating HUD pill (`NSPanel`).
- **Windows:** Uses Win32 `SetWindowsHookExW`, `SendInput`, and the native Windows Clipboard API via `ctypes`.
- **Shared Core:** Platform-agnostic 9-slot manager and chord/direct state machine in `clippy/core/`.

---

## Development

### Run from Source
```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

### Run Unit Tests
```bash
python -m unittest discover -s tests -v
```

### Build macOS `.app` & `.dmg` Locally
```bash
chmod +x scripts/build_mac.sh
./scripts/build_mac.sh
```

### Auto-Build Both macOS `.dmg` & Windows `.exe` via GitHub Actions
Push a version tag (`v*`) to trigger `.github/workflows/release.yml` and publish both installers to GitHub Releases:
```bash
git tag v1.0.1
git push origin v1.0.1
```

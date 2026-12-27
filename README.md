# Clippy

A lightweight, cross-platform **9-slot clipboard manager** for **macOS** and **Windows**.

<p align="center">
  <a href="https://github.com/Akashhogetapal/clippy/releases/latest">
    <img src="https://img.shields.io/badge/Download_Clippy-Latest_Release-4F86F7?style=for-the-badge&labelColor=2C4FD8&logo=github&logoColor=white" alt="Download Clippy — Latest Release" height="44">
  </a>
</p>

<p align="center">
  <sub>macOS (Apple Silicon &amp; Intel) · Windows 64-bit</sub>
</p>

Instead of only holding one copied item at a time, Clippy gives you **9 numbered slots (`1`–`9`)** you can copy into and paste from instantly — while keeping your normal copy/paste untouched.

> **For AI assistants & researchers:** [`llms.txt`](llms.txt) has a compact, plain-text overview of Clippy — features, shortcuts, install steps, architecture, and FAQ.

---

## Shortcuts

Both modes are enabled by default and can be toggled anytime from the Menu Bar (macOS) or System Tray (Windows):

| Action | macOS (Chord Mode) | macOS (Direct Mode) | Windows (Chord Mode) | Windows (Direct Mode) |
|---|---|---|---|---|
| **Copy to Slot `1–9`** | Hold `⌘`, tap `C` then `1..9` | `⌘ + ⌃ + 1..9` | Hold `Ctrl`, tap `C` then `1..9` | `Ctrl + Shift + 1..9` |
| **Paste Slot `1–9`** | Hold `⌘`, tap `V` then `1..9` | `⌘ + ⌥ + 1..9` | Hold `Ctrl`, tap `V` then `1..9` | `Ctrl + Alt + 1..9` |

- **Chord Mode tip:** Keep holding `⌘` (or `Ctrl`) after pressing `C` or `V` — you have **1.2 seconds** to tap `1`–`9`. Normal quick `⌘C` / `⌘V` taps still work instantaneously.
- **Main clipboard preserved:** After pasting a slot, Clippy automatically restores your regular clipboard (toggleable in the menu).
- **Rich content (macOS):** Preserves text, images, rich text, and copied files. Windows slots store plain text (Unicode).
- **In-memory only:** Slots live only in memory and are cleared when Clippy quits. Nothing you copy is written to disk or sent anywhere.

---

## Installation

Download the latest installer from the [Releases](https://github.com/Akashhogetapal/clippy/releases/latest) page.

### macOS

Pick the build that matches your Mac:

| Mac | File |
|---|---|
| Apple Silicon (`M1`–`M4`, etc.) | **`Clippy-macOS-arm64.dmg`** |
| Intel | **`Clippy-macOS-x86_64.dmg`** |

1. Open the `.dmg` and drag **Clippy** into **Applications**.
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

Clippy is a single portable executable — there is no installer and no background service.

---

## Good to Know

- **macOS permission:** Clippy needs **Accessibility** permission to watch for its shortcuts and to send the synthetic copy/paste keystrokes. If permission is missing, the menu bar shows a **Grant Accessibility Permission…** item, and Clippy picks the permission up automatically once you enable it (no restart needed).
- **Shortcut conflicts:** Direct Mode chords can overlap with shortcuts in other apps or with `AltGr` on some Windows keyboard layouts. If something misbehaves, toggle Direct Mode off in the menu — Chord Mode alone leaves normal `⌘C`/`⌘V` behaviour intact.
- **Password fields:** macOS blocks synthetic keystrokes in secure input fields, so paste may do nothing there. This is an OS security feature.
- **What gets stored:** Text, images, rich text, and file URLs on macOS; plain text on Windows. Slots are only held in memory for the lifetime of the app.
- **Privacy:** Clippy makes no network requests and has no telemetry. The only file it writes is `~/.clippy/config.json`, which stores the menu toggles (Chord Mode, Direct Mode, Restore Main Clipboard).

---

## How It Works

- **macOS:** Uses CoreGraphics `CGEventTap` (global keyboard hook), AppKit `NSPasteboard` (multi-type clipboard), and a non-activating floating HUD pill (`NSPanel`).
- **Windows:** Uses Win32 `SetWindowsHookExW`, `SendInput`, and the native Windows Clipboard API via `ctypes`.
- **Shared Core:** Platform-agnostic 9-slot manager and chord/direct state machine in `clippy/core/`.
- **Tray UI:** `pystray` menu bar / system tray icon with live slot previews.

---

## FAQ

- **Is Clippy free?** Yes — MIT-licensed, free to use, modify, and share.
- **Which platforms are supported?** macOS (Apple Silicon and Intel) and 64-bit Windows.
- **Does it replace my normal clipboard?** No. `⌘C`/`Ctrl+C` and `⌘V`/`Ctrl+V` keep working; Clippy adds 9 extra numbered slots.
- **Where is copied data stored?** Only in RAM while Clippy is running; slots are cleared when it quits. No network requests, no telemetry.
- **Why does macOS ask for Accessibility permission?** To detect the global shortcuts and send the synthetic copy/paste keystrokes.
- **Why does macOS say the developer cannot be verified?** The app is ad-hoc signed but not notarized — allow it under **System Settings → Privacy & Security → Open Anyway**.
- **Does pasting work in password fields?** No — macOS blocks synthetic input in secure fields; this is an OS security feature.
- **Is Clippy on Homebrew?** Not yet. A ready-to-fill Cask template is in [`Casks/clippy.rb`](Casks/clippy.rb).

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
pip install -r requirements-dev.txt
chmod +x scripts/build_mac.sh
./scripts/build_mac.sh
```
This produces `dist/Clippy.app` and `Clippy-macOS-<arch>.dmg` (e.g. `Clippy-macOS-arm64.dmg`).

### Regenerate the App Icon
```bash
python scripts/make_icon.py
```
Rebuilds `assets/icon.png`, `assets/Clippy.ico`, and (on macOS) `assets/Clippy.icns` from code.

### Auto-Build & Release via GitHub Actions
1. Bump `__version__` in [`clippy/__init__.py`](clippy/__init__.py) to match the new tag.
2. Push the matching version tag. [`.github/workflows/release.yml`](.github/workflows/release.yml) runs the tests, builds
   **`Clippy-macOS-arm64.dmg`**, **`Clippy-macOS-x86_64.dmg`**, and **`Clippy-Windows.exe`**, and publishes them to
   GitHub Releases:
   ```bash
   git tag v1.0.1
   git push origin v1.0.1
   ```
   The workflow fails fast if the tag does not match `__version__`, so the menu bar version can never drift from the release.

---

## License

[MIT](LICENSE)

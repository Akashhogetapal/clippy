# Clippy

A lightweight, cross-platform **9-slot clipboard manager** for **macOS** and **Windows**.

Instead of only holding one copied item at a time, Clippy gives you **9 numbered slots (`1`–`9`)** you can copy into and paste from instantly — while keeping your normal copy/paste untouched.

---

## Shortcuts

Both modes are enabled by default and can be toggled anytime from the Menu Bar (macOS) or System Tray (Windows):

| Action | macOS (Chord Mode) | macOS (Direct Mode) | Windows (Chord Mode) | Windows (Direct Mode) |
|---|---|---|---|---|
| **Copy to Slot `1–9`** | `⌘ + C` then `1..9` | `⌘ + ⌃ + 1..9` | `Ctrl + C` then `1..9` | `Ctrl + Shift + 1..9` |
| **Paste Slot `1–9`** | `⌘ + V` then `1..9` | `⌘ + ⌥ + 1..9` | `Ctrl + V` then `1..9` | `Ctrl + Alt + 1..9` |

- **Normal `⌘C / ⌘V` (or `Ctrl+C / Ctrl+V`)** continue to work normally.
- After pasting a slot, Clippy **restores your main clipboard** automatically (toggleable in the menu).

---

## Install (for Friends)

### macOS
1. Download **`Clippy-macOS.dmg`** from the [Releases](https://github.com/Akashhogetapal/clippy/releases) page and drag **Clippy** into **Applications**.
2. First launch (unsigned app): Right-click `Clippy.app` → **Open** (or run `xattr -cr /Applications/Clippy.app`).
3. Grant **Accessibility** permission when prompted (**System Settings → Privacy & Security → Accessibility → Clippy**).

*(Optional Homebrew install if you publish the `homebrew-tap` repo: `brew install --cask Akashhogetapal/tap/clippy`)*

### Windows
1. Download **`Clippy-Windows.exe`** from the [Releases](https://github.com/Akashhogetapal/clippy/releases) page and double-click it.
2. Look for the **Clippy** icon in the Windows system tray (bottom-right).

---

## Run from Source (Development)

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

### Build macOS `.app` & `.dmg` Locally
```bash
chmod +x scripts/build_mac.sh
./scripts/build_mac.sh
```

### Auto-Build Both macOS `.dmg` & Windows `.exe` via GitHub Actions
Push a version tag and GitHub will compile both installers and publish a Release automatically:
```bash
git tag v1.0.0
git push origin v1.0.0
```

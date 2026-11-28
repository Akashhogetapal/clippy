#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

PYTHON="${ROOT_DIR}/.venv/bin/python"
PYINSTALLER="${ROOT_DIR}/.venv/bin/pyinstaller"

if [[ ! -x "$PYINSTALLER" ]]; then
  echo "Error: .venv not found. Run: python3 -m venv .venv && .venv/bin/pip install -r requirements.txt"
  exit 1
fi

echo "==> Building Clippy.app..."
rm -rf build dist Clippy-macOS.dmg
export PYINSTALLER_CONFIG_DIR="$ROOT_DIR/build/pyinstaller_cache"

"$PYINSTALLER" \
  --noconfirm \
  --windowed \
  --name "Clippy" \
  --osx-bundle-identifier "com.akashhogetapal.clippy" \
  --hidden-import "pystray._darwin" \
  run.py

# Hide from Dock (Menu Bar only app) by setting LSUIElement = true in Info.plist
PLIST="dist/Clippy.app/Contents/Info.plist"
/usr/libexec/PlistBuddy -c "Add :LSUIElement bool true" "$PLIST" 2>/dev/null || \
  /usr/libexec/PlistBuddy -c "Set :LSUIElement true" "$PLIST"

# Ad-hoc codesign so macOS accepts the bundle cleanly
codesign --force --deep --sign - "dist/Clippy.app"

echo "==> Packaging Clippy-macOS.dmg..."
STAGING="build/dmg_staging"
rm -rf "$STAGING"
mkdir -p "$STAGING"
cp -R "dist/Clippy.app" "$STAGING/"
ln -s /Applications "$STAGING/Applications"

hdiutil create \
  -volname "Clippy" \
  -srcfolder "$STAGING" \
  -ov \
  -format UDZO \
  "Clippy-macOS.dmg"

echo "==> Done! Created:"
echo "    - dist/Clippy.app"
echo "    - Clippy-macOS.dmg"

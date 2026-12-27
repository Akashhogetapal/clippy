#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "Error: this script must be run on macOS."
  exit 1
fi

ARCH="$(uname -m)"
case "$ARCH" in
  arm64|x86_64) ;;
  *)
    echo "Error: unsupported macOS architecture '$ARCH' (expected arm64 or x86_64)."
    exit 1
    ;;
esac

PYTHON="${ROOT_DIR}/.venv/bin/python"
PYINSTALLER="${ROOT_DIR}/.venv/bin/pyinstaller"
DMG_NAME="Clippy-macOS-${ARCH}.dmg"

if [[ ! -x "$PYINSTALLER" ]]; then
  echo "Error: .venv or PyInstaller not found. Run: python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt"
  exit 1
fi

APP_VERSION="$("$PYTHON" -c 'import clippy; print(clippy.__version__)')"

echo "==> Building Clippy.app v${APP_VERSION} (${ARCH})..."
rm -rf build dist
rm -f "$DMG_NAME"
export PYINSTALLER_CONFIG_DIR="$ROOT_DIR/build/pyinstaller_cache"

"$PYINSTALLER" \
  --noconfirm \
  --windowed \
  --name "Clippy" \
  --osx-bundle-identifier "com.akashhogetapal.clippy" \
  --icon "${ROOT_DIR}/assets/Clippy.icns" \
  --hidden-import "pystray._darwin" \
  run.py

PLIST="dist/Clippy.app/Contents/Info.plist"
# Hide from Dock (Menu Bar only app) by setting LSUIElement = true in Info.plist
/usr/libexec/PlistBuddy -c "Add :LSUIElement bool true" "$PLIST" 2>/dev/null || \
  /usr/libexec/PlistBuddy -c "Set :LSUIElement true" "$PLIST"
# Stamp the bundle version so Finder / System Settings match the app version
/usr/libexec/PlistBuddy -c "Set :CFBundleShortVersionString ${APP_VERSION}" "$PLIST" 2>/dev/null || \
  /usr/libexec/PlistBuddy -c "Add :CFBundleShortVersionString string ${APP_VERSION}" "$PLIST"
/usr/libexec/PlistBuddy -c "Set :CFBundleVersion ${APP_VERSION}" "$PLIST" 2>/dev/null || \
  /usr/libexec/PlistBuddy -c "Add :CFBundleVersion string ${APP_VERSION}" "$PLIST"

# Ad-hoc codesign so macOS accepts the bundle cleanly
codesign --force --deep --sign - "dist/Clippy.app"

echo "==> Packaging ${DMG_NAME}..."
STAGING="build/dmg_staging"
rm -rf "$STAGING"
mkdir -p "$STAGING"
cp -R "dist/Clippy.app" "$STAGING/"
ln -s /Applications "$STAGING/Applications"
rm -f "$DMG_NAME"

# Newer macOS (26+) replaces hdiutil with `diskutil image create`. Probe by
# actually running it: `--help` exits 0 even on releases that lack the verb.
if ! diskutil image create from \
  --format UDZO \
  --volumeName "Clippy" \
  "$STAGING" \
  "$DMG_NAME" >/dev/null 2>&1; then
  rm -f "$DMG_NAME"
  hdiutil create \
    -volname "Clippy" \
    -srcfolder "$STAGING" \
    -ov \
    -format UDZO \
    "$DMG_NAME"
fi

echo "==> Done! Created:"
echo "    - dist/Clippy.app"
echo "    - ${DMG_NAME}"

"""Generate Clippy's app icon assets from code.

Usage:
    python scripts/make_icon.py

Writes assets/icon.png (1024x1024), assets/Clippy.ico (Windows) and, when run
on macOS, assets/Clippy.icns (via `iconutil`).
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

# Colours
BG_TOP = (96, 160, 255)      # lighter blue (top-left of gradient)
BG_BOTTOM = (47, 84, 224)    # deeper blue (bottom-right of gradient)
GLYPH = (255, 255, 255, 255)
GLYPH_SOFT = (255, 255, 255, 205)


def _vertical_gradient(size: int, top: tuple[int, int, int], bottom: tuple[int, int, int]) -> Image.Image:
    grad = Image.new("RGB", (1, size))
    for y in range(size):
        t = y / max(size - 1, 1)
        grad.putpixel(
            (0, y),
            tuple(int(round(top[i] + (bottom[i] - top[i]) * t)) for i in range(3)),
        )
    return grad.resize((size, size))


def draw_icon(size: int = 1024) -> Image.Image:
    """Draw the Clippy icon: a stacked-clipboard glyph on a blue rounded square."""
    # Supersample for smooth edges, then downscale.
    hi = size * 2
    canvas = Image.new("RGBA", (hi, hi), (0, 0, 0, 0))

    # Rounded-square gradient background
    grad = _vertical_gradient(hi, BG_TOP, BG_BOTTOM).convert("RGBA")
    mask = Image.new("L", (hi, hi), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, hi - 1, hi - 1], radius=int(hi * 0.225), fill=255)
    canvas.paste(grad, (0, 0), mask)

    # Subtle highlight along the top edge
    shine = Image.new("RGBA", (hi, hi), (0, 0, 0, 0))
    shine_draw = ImageDraw.Draw(shine)
    shine_draw.rounded_rectangle(
        [0, 0, hi - 1, hi - 1],
        radius=int(hi * 0.225),
        outline=(255, 255, 255, 46),
        width=max(int(hi * 0.006), 2),
    )
    canvas = Image.alpha_composite(canvas, shine)

    draw = ImageDraw.Draw(canvas)

    # Map the 64x64 menu bar glyph geometry onto the icon canvas.
    unit = hi * 0.0122
    cx = cy = hi / 2.0

    def p(gx: float, gy: float) -> tuple[float, float]:
        return (cx + (gx - 32.0) * unit, cy + (gy - 32.0) * unit)

    def rect(gx0: float, gy0: float, gx1: float, gy1: float) -> list[float]:
        x0, y0 = p(gx0, gy0)
        x1, y1 = p(gx1, gy1)
        return [x0, y0, x1, y1]

    stroke = max(int(4.0 * unit), 4)

    # Back card (slightly translucent)
    draw.rounded_rectangle(
        rect(18, 8, 55, 49),
        radius=7 * unit,
        outline=GLYPH_SOFT,
        width=stroke,
    )
    # Front clipboard body
    draw.rounded_rectangle(
        rect(9, 16, 46, 57),
        radius=7 * unit,
        fill=(47, 84, 224, 255),
        outline=GLYPH,
        width=stroke,
    )
    # Top clip
    draw.rounded_rectangle(
        rect(19, 10.5, 36, 21.5),
        radius=3.2 * unit,
        fill=GLYPH,
    )
    # Slot indicator lines
    for y, x1 in ((30, 38), (39, 36), (48, 32)):
        x0, yy = p(17, y)
        xx1, _ = p(x1, y)
        draw.line([x0, yy, xx1, yy], fill=GLYPH, width=max(int(3.2 * unit), 4))

    return canvas.resize((size, size), Image.LANCZOS)


def main() -> None:
    ASSETS.mkdir(exist_ok=True)
    icon = draw_icon(1024)
    png_path = ASSETS / "icon.png"
    icon.save(png_path)
    print(f"wrote {png_path}")

    ico_path = ASSETS / "Clippy.ico"
    icon.save(ico_path, format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print(f"wrote {ico_path}")

    if sys.platform == "darwin" and shutil.which("iconutil"):
        with tempfile.TemporaryDirectory() as tmp:
            iconset = Path(tmp) / "Clippy.iconset"
            iconset.mkdir()
            specs = [
                ("icon_16x16.png", 16),
                ("icon_16x16@2x.png", 32),
                ("icon_32x32.png", 32),
                ("icon_32x32@2x.png", 64),
                ("icon_128x128.png", 128),
                ("icon_128x128@2x.png", 256),
                ("icon_256x256.png", 256),
                ("icon_256x256@2x.png", 512),
                ("icon_512x512.png", 512),
                ("icon_512x512@2x.png", 1024),
            ]
            for name, px in specs:
                resized = icon.resize((px, px), Image.LANCZOS) if px != 1024 else icon
                resized.save(iconset / name)
            icns_path = ASSETS / "Clippy.icns"
            subprocess.run(
                ["iconutil", "-c", "icns", str(iconset), "-o", str(icns_path)],
                check=True,
            )
            print(f"wrote {icns_path}")
    else:
        print("skipping Clippy.icns (iconutil is only available on macOS)")


if __name__ == "__main__":
    main()

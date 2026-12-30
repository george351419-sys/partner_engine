# -*- coding: utf-8 -*-
"""Generate deterministic PWA icons for partner_engine."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ICON_DIR = HERE / "pwa" / "icons"
FONT_PATH = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"
PAPER = "#f5f1e8"
SEAL = "#c1553b"
SEAL_DARK = "#8f3220"
INK = "#fff7ef"


def _font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_PATH, size=size)


def _draw_char(img: Image.Image, size: int, char: str, fill: str) -> None:
    draw = ImageDraw.Draw(img)
    font = _font(int(size * 0.44))
    draw.text((size / 2, size / 2 + size * 0.02), char, font=font, fill=fill, anchor="mm")


def render_any(size: int) -> Image.Image:
    img = Image.new("RGB", (size, size), PAPER)
    draw = ImageDraw.Draw(img)
    seal = int(size * 0.70)
    x0 = (size - seal) // 2
    y0 = (size - seal) // 2
    x1 = x0 + seal
    y1 = y0 + seal
    radius = int(size * 0.16)
    draw.rounded_rectangle([x0, y0, x1, y1], radius=radius, fill=SEAL)
    draw.rounded_rectangle([x0, y0, x1, y1], radius=radius, outline=SEAL_DARK, width=max(2, size // 128))
    _draw_char(img, size, "合", INK)
    return img


def render_maskable(size: int) -> Image.Image:
    img = Image.new("RGB", (size, size), SEAL)
    # Maskable icons must keep key content inside the central 80% safe zone.
    _draw_char(img, int(size * 0.78), "合", INK)
    return img


def main() -> None:
    ICON_DIR.mkdir(parents=True, exist_ok=True)
    render_any(192).save(ICON_DIR / "icon-192.png", optimize=True)
    render_any(512).save(ICON_DIR / "icon-512.png", optimize=True)
    render_maskable(512).save(ICON_DIR / "maskable-512.png", optimize=True)
    render_any(180).save(ICON_DIR / "apple-touch-icon.png", optimize=True)
    print(f"icons written to {ICON_DIR}")


if __name__ == "__main__":
    main()

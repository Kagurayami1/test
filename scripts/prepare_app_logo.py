#!/usr/bin/env python3
"""将 logo3.png 裁切留白并导出为标题栏用的小图 logo_app.png。"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "resources" / "icons" / "logo3.png"
OUT = ROOT / "resources" / "icons" / "logo_app.png"
MAX_WIDTH = 480
OUT_HEIGHT = 64
THRESHOLD = 14


def _bbox_non_black(img: Image.Image) -> tuple[int, int, int, int]:
    rgb = img.convert("RGB")
    w, h = rgb.size
    pixels = rgb.load()
    top = h
    bottom = 0
    left = w
    right = 0
    for y in range(h):
        for x in range(w):
            r, g, b = pixels[x, y]
            if r > THRESHOLD or g > THRESHOLD or b > THRESHOLD:
                top = min(top, y)
                bottom = max(bottom, y)
                left = min(left, x)
                right = max(right, x)
    if right < left or bottom < top:
        return 0, 0, w, h
    return left, top, right + 1, bottom + 1


def main() -> int:
    if not SRC.is_file():
        print(f"找不到源图: {SRC}", file=sys.stderr)
        return 1

    img = Image.open(SRC).convert("RGBA")
    print(f"源图: {SRC.name} {img.size[0]}x{img.size[1]}")

    if img.width > MAX_WIDTH:
        ratio = MAX_WIDTH / img.width
        img = img.resize((MAX_WIDTH, int(img.height * ratio)), Image.Resampling.LANCZOS)

    box = _bbox_non_black(img)
    img = img.crop(box)

    ratio = OUT_HEIGHT / img.height
    out_w = max(1, int(img.width * ratio))
    img = img.resize((out_w, OUT_HEIGHT), Image.Resampling.LANCZOS)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    # 标题栏深色背景，保留 RGBA 以便边缘抗锯齿
    img.save(OUT, format="PNG", optimize=True)
    print(f"已写出: {OUT} ({img.size[0]}x{img.size[1]}, {OUT.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

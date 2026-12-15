#!/usr/bin/env python3
"""Turn a photo into the square portrait used in the hero card.

Usage:
  python scripts/build_portrait.py path/to/photo.png [--crop x0 y0 x1 y1] [--size 48]

Best input: a PNG with a transparent background (cut out with any
background remover). Without transparency the whole crop is used.
Writes data/portrait.json; then run scripts/render.py.
Needs Pillow:  pip install pillow
"""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent.parent
LEVELS = 6  # brightness steps, 0 = darkest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("photo")
    ap.add_argument("--crop", nargs=4, type=int, metavar=("X0", "Y0", "X1", "Y1"))
    ap.add_argument("--size", type=int, default=48, help="squares per side")
    ap.add_argument("--min-alpha", type=float, default=0.45)
    args = ap.parse_args()

    im = Image.open(args.photo).convert("RGBA")
    if args.crop:
        im = im.crop(tuple(args.crop))
    side = min(im.size)
    im = im.crop(((im.width - side) // 2, (im.height - side) // 2,
                  (im.width - side) // 2 + side, (im.height - side) // 2 + side))

    n = args.size
    alpha = im.getchannel("A").resize((n, n), Image.BOX)
    # Composite on black so the soft cut-out edge doesn't glow.
    black = Image.new("RGBA", im.size, (0, 0, 0, 255))
    gray = ImageOps.grayscale(Image.alpha_composite(black, im).convert("RGB"))
    try:  # local contrast brings out eyes, brows and beard
        import cv2
        import numpy as np
        g = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(4, 4)).apply(np.array(gray))
        gray = Image.fromarray(g)
    except ImportError:
        gray = ImageOps.autocontrast(gray, cutoff=2)
    gray = gray.filter(ImageFilter.UnsharpMask(3, 120, 2)).resize((n, n), Image.LANCZOS)

    # Equalise over the person's pixels only, so every shade gets used.
    inside = [(x, y) for y in range(n) for x in range(n)
              if alpha.getpixel((x, y)) / 255 >= args.min_alpha]
    vals = sorted(gray.getpixel(p) for p in inside)
    def rank(v):
        lo, hi = 0, len(vals)
        while lo < hi:
            mid = (lo + hi) // 2
            if vals[mid] < v:
                lo = mid + 1
            else:
                hi = mid
        return lo / max(1, len(vals) - 1)

    inset = set(inside)
    cells = []
    for x, y in inside:
        level = min(LEVELS - 1, int(rank(gray.getpixel((x, y))) * LEVELS))
        # Edge squares pick up the old background through the hair; keep them dim.
        if any((x + dx, y + dy) not in inset for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))) and y < n - 1:
            level = min(level, 2)
        cells.append([x, y, level])
    cells.sort(key=lambda c: (c[1], c[0]))

    out = {"size": n, "levels": LEVELS, "cells": cells}
    (ROOT / "data" / "portrait.json").write_text(json.dumps(out, separators=(",", ":")))
    print(f"portrait: {len(cells)} squares on a {n}x{n} grid")


if __name__ == "__main__":
    main()

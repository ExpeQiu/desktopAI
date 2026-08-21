#!/usr/bin/env python3
"""抠掉姿态图白底，对齐 walk 帧高度。"""
from __future__ import annotations

import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

SRC = Path("/Users/expeqiu/.cursor/projects/Volumes-Lexar-git-10-baseTools/assets")
DST = Path(__file__).resolve().parents[1] / "overlay" / "renderer" / "assets"
REF = DST / "digital-human.png"

FILES = [
    "digital-human-sit.png",
    "digital-human-handstand.png",
    "digital-human-sleep.png",
    "digital-human-flip-1.png",
    "digital-human-flip-2.png",
    "digital-human-flip-3.png",
]


def knockout(src_path: Path, dst_path: Path, target_h: int) -> None:
    bgr = cv2.imread(str(src_path), cv2.IMREAD_COLOR)
    if bgr is None:
        raise FileNotFoundError(src_path)
    h, w = bgr.shape[:2]
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    mn = rgb.min(axis=2)
    content = mn < 248
    ys, xs = np.where(content)
    if xs.size == 0:
        raise RuntimeError(f"no content: {src_path}")
    pad = 24
    x0 = max(0, int(xs.min()) - pad)
    y0 = max(0, int(ys.min()) - pad)
    x1 = min(w, int(xs.max()) + pad)
    y1 = min(h, int(ys.max()) + pad)
    mask = np.zeros((h, w), np.uint8)
    bgd = np.zeros((1, 65), np.float64)
    fgd = np.zeros((1, 65), np.float64)
    rect = (x0, y0, max(1, x1 - x0), max(1, y1 - y0))
    cv2.grabCut(bgr, mask, rect, bgd, fgd, 6, cv2.GC_INIT_WITH_RECT)
    fg = (mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD)
    alpha = np.where(fg, 255, 0).astype(np.uint8)
    mx = rgb.max(axis=2)
    near_white = (mn >= 248) & ((mx - mn) <= 8)
    alpha[near_white & (mask != cv2.GC_FGD)] = 0
    kernel = np.ones((3, 3), np.uint8)
    alpha = cv2.morphologyEx(alpha, cv2.MORPH_CLOSE, kernel)
    alpha = cv2.GaussianBlur(alpha, (3, 3), 0)
    im = Image.fromarray(np.dstack([rgb, alpha]), "RGBA")
    bbox = im.getbbox()
    if not bbox:
        raise RuntimeError(f"empty after knockout: {src_path}")
    bx0, by0, bx1, by1 = bbox
    extra = 16
    cropped = im.crop(
        (max(0, bx0 - extra), max(0, by0 - extra), min(w, bx1 + extra), min(h, by1 + extra))
    )
    cw, ch = cropped.size
    new_w = max(1, int(round(cw * (target_h / ch))))
    resized = cropped.resize((new_w, target_h), Image.Resampling.LANCZOS)
    resized.save(dst_path)
    print(f"saved {dst_path.name} {resized.size}")


def main() -> int:
    target_h = Image.open(REF).size[1]
    for name in FILES:
        knockout(SRC / name, DST / name, target_h)
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Synthetic walk-around video generator. NOT representative of real footage:
it only exercises plumbing (probe/extract/blur logic), never segmentation quality."""
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np


def make_video(path: Path, duration_s: float = 20, fps: int = 30, size=(1280, 720),
               blur_ranges: list[tuple[float, float]] = (), shake_px: int = 6,
               rotation: int | None = None, seed: int = 0) -> Path:
    """Draw a textured box 'car' whose apparent width follows |cos(angle)| over one lap.
    A bar along the top encodes time (0..1) so tests can recover each frame's timestamp."""
    rng = np.random.default_rng(seed)
    w, h = size
    bg = np.tile(np.linspace(170, 215, w, dtype=np.uint8), (h, 1))
    bg = cv2.cvtColor(bg, cv2.COLOR_GRAY2BGR)
    tex = rng.integers(0, 255, (200, 400), dtype=np.uint8)
    tex = cv2.cvtColor(tex, cv2.COLOR_GRAY2BGR)
    n = int(duration_s * fps)
    with tempfile.TemporaryDirectory() as td:
        for i in range(n):
            t = i / fps
            ang = 2 * np.pi * t / duration_s
            frame = bg.copy()
            cw = int(80 + 420 * abs(np.cos(ang)))
            ch = 200
            car = cv2.resize(tex, (cw, ch))
            dx = int(rng.integers(-shake_px, shake_px + 1))
            dy = int(rng.integers(-shake_px, shake_px + 1))
            x0, y0 = w // 2 - cw // 2 + dx, h // 2 - ch // 2 + dy + 80
            frame[y0:y0 + ch, x0:x0 + cw] = car
            cv2.rectangle(frame, (0, 0), (int(w * t / duration_s), 20), (255, 255, 255), -1)
            if any(a <= t < b for a, b in blur_ranges):
                frame = cv2.GaussianBlur(frame, (0, 0), 9)
            cv2.imwrite(f"{td}/f_{i:05d}.png", frame)
        out = Path(path)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-i", f"{td}/f_%05d.png",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", str(out)], check=True)
    if rotation is not None:  # remux with a display matrix, as phones do
        rot = out.with_name(out.stem + "_rot.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-display_rotation", str(rotation),
                        "-i", str(out), "-c", "copy", str(rot)], check=True)
        out.unlink()
        rot.rename(out)
    return out

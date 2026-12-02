"""ffprobe wrapper and early video validation."""
from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

from . import errors
from .config import Config, DEFAULT


@dataclass(frozen=True)
class VideoInfo:
    duration_s: float
    width: int       # display width, after applying rotation metadata
    height: int      # display height, after applying rotation metadata
    fps: float
    rotation: int    # degrees, as stored in metadata (0/90/180/270)


def _rotation(stream: dict) -> int:
    for sd in stream.get("side_data_list", []) or []:
        if "rotation" in sd:
            return int(round(float(sd["rotation"]))) % 360
    rot = (stream.get("tags") or {}).get("rotate")
    return int(rot) % 360 if rot else 0


def probe(path: str | Path) -> VideoInfo:
    """Read video metadata. Raises SpinError(VIDEO_UNREADABLE) if it can't be decoded."""
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_streams",
             "-show_format", "-of", "json", str(path)],
            capture_output=True, text=True, timeout=60, check=True,
        ).stdout
        data = json.loads(out)
        stream = data["streams"][0]
        w, h = int(stream["width"]), int(stream["height"])
        rot = _rotation(stream)
        if rot in (90, 270):
            w, h = h, w
        duration = float(stream.get("duration") or data["format"]["duration"])
        fps = float(Fraction(stream.get("avg_frame_rate") or stream["r_frame_rate"]))
    except (subprocess.SubprocessError, OSError, KeyError, IndexError, ValueError, ZeroDivisionError):
        raise errors.video_unreadable()
    if duration <= 0 or w <= 0 or h <= 0:
        raise errors.video_unreadable()
    return VideoInfo(duration, w, h, fps, rot)


def validate(info: VideoInfo, cfg: Config = DEFAULT) -> None:
    if info.duration_s < cfg.min_duration_s:
        raise errors.video_too_short(info.duration_s, cfg.min_duration_s)
    if info.duration_s > cfg.max_duration_s:
        raise errors.video_too_long(info.duration_s, cfg.max_duration_s)
    if min(info.width, info.height) < cfg.min_short_side_px:
        raise errors.resolution_too_low(info.width, info.height, cfg.min_short_side_px)

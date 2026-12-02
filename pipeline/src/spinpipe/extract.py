"""Candidate frame extraction with ffmpeg, evenly spaced in time."""
from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

from . import errors
from .config import Config, DEFAULT
from .probe import VideoInfo


@dataclass(frozen=True)
class Candidate:
    index: int
    time_s: float
    path: Path


def extract_candidates(video: str | Path, info: VideoInfo, out_dir: str | Path,
                       cfg: Config = DEFAULT) -> list[Candidate]:
    """Extract ~target_frames*oversample frames evenly spaced over the video.

    ffmpeg applies rotation metadata automatically, so frames come out upright.
    Frames are downscaled (never upscaled) so the long side is <= candidate_max_side_px.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    n = cfg.target_frames * cfg.oversample
    fps = n / info.duration_s
    m = cfg.candidate_max_side_px
    vf = f"fps={fps:.6f},scale='min({m},iw)':'min({m},ih)':force_original_aspect_ratio=decrease"
    pattern = out_dir / "cand_%04d.jpg"
    try:
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i", str(video), "-an", "-vf", vf,
             "-q:v", "2", str(pattern)],
            capture_output=True, text=True, timeout=600, check=True,
        )
    except (subprocess.SubprocessError, OSError):
        raise errors.video_unreadable()
    files = sorted(out_dir.glob("cand_*.jpg"))
    if not files:
        raise errors.video_unreadable()
    step = info.duration_s / len(files)
    # fps filter samples at the start of each interval; report the interval midpoint
    return [Candidate(i, (i + 0.5) * step, p) for i, p in enumerate(files)]

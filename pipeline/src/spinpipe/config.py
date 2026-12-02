"""All tunable thresholds in one place."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    # Video acceptance
    min_duration_s: float = 15.0
    max_duration_s: float = 240.0
    min_short_side_px: int = 480
    # Frame selection
    target_frames: int = 32          # final frames wanted (24..36)
    min_frames: int = 24
    max_frames: int = 36
    oversample: int = 3              # candidates = target * oversample
    candidate_max_side_px: int = 1920


DEFAULT = Config()

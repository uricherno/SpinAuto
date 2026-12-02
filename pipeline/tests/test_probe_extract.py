import cv2
import pytest

from spinpipe import errors
from spinpipe.config import DEFAULT
from spinpipe.extract import extract_candidates
from spinpipe.probe import probe, validate


def test_probe_basic(video):
    info = probe(video)
    assert abs(info.duration_s - 20) < 0.2
    assert (info.width, info.height) == (1280, 720)
    validate(info)


def test_probe_applies_rotation(video_rot):
    info = probe(video_rot)
    assert info.rotation in (90, 270)
    assert (info.width, info.height) == (720, 1280)  # display dims are swapped


def test_unreadable_file(tmp_path):
    bad = tmp_path / "x.mp4"
    bad.write_bytes(b"not a video")
    with pytest.raises(errors.SpinError) as e:
        probe(bad)
    assert e.value.code == "VIDEO_UNREADABLE"
    with pytest.raises(errors.SpinError):
        probe(tmp_path / "missing.mp4")


def test_too_short(video_short):
    with pytest.raises(errors.SpinError) as e:
        validate(probe(video_short))
    assert e.value.code == "VIDEO_TOO_SHORT"
    assert e.value.tips


def test_extract_count_and_even_timing(video, tmp_path):
    info = probe(video)
    cands = extract_candidates(video, info, tmp_path)
    expected = DEFAULT.target_frames * DEFAULT.oversample
    assert abs(len(cands) - expected) <= 1
    # The top bar encodes time: its white width / frame width ~= t / duration.
    for c in (cands[0], cands[len(cands) // 2], cands[-1]):
        img = cv2.imread(str(c.path), cv2.IMREAD_GRAYSCALE)
        row = img[5]
        frac = (row > 240).sum() / img.shape[1]
        assert abs(frac - c.time_s / info.duration_s) < 0.002, (c.index, frac, c.time_s)


def test_extract_respects_rotation(video_rot, tmp_path):
    info = probe(video_rot)
    cands = extract_candidates(video_rot, info, tmp_path)
    img = cv2.imread(str(cands[0].path))
    assert img.shape[0] > img.shape[1]  # portrait, upright

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from synth import make_video  # noqa: E402


@pytest.fixture(scope="session")
def video(tmp_path_factory):
    return make_video(tmp_path_factory.mktemp("v") / "lap.mp4", duration_s=20)


@pytest.fixture(scope="session")
def video_rot(tmp_path_factory):
    return make_video(tmp_path_factory.mktemp("r") / "rot.mp4", duration_s=20, rotation=90)


@pytest.fixture(scope="session")
def video_short(tmp_path_factory):
    return make_video(tmp_path_factory.mktemp("s") / "short.mp4", duration_s=5)

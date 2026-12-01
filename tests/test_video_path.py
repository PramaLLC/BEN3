from pathlib import Path
from ben3 import BEN3


def test_default_video_output():
    assert BEN3._resolve_video_output_path("clip.mp4", None, False) == Path("clip_foreground.mp4")


def test_webm_output_suffix():
    assert BEN3._resolve_video_output_path("clip.mp4", "out.mp4", True) == Path("out.webm")

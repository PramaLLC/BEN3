from io import BytesIO
from pathlib import Path
import subprocess

from PIL import Image
import pytest

import studio_video
import web_app


@pytest.fixture
def clip(tmp_path):
    path = tmp_path / "clip.mp4"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "color=red:s=32x24:r=2",
                    "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100", "-t", "1", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", str(path)], check=True)
    return path


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(web_app, "STORE", tmp_path / "jobs")
    monkeypatch.setattr(web_app, "jobs", {})
    monkeypatch.setattr(web_app, "exports", {})
    monkeypatch.setattr(web_app.executor, "submit", lambda *args: None)
    monkeypatch.setattr(web_app.export_executor, "submit", lambda *args: None)
    web_app.app.config.update(TESTING=True)
    return web_app.app.test_client()


def test_upload_video_poster_metadata_and_cancel_retry(client, clip):
    response = client.post("/api/jobs", data={"file": (BytesIO(clip.read_bytes()), "../视频.mp4")})
    assert response.status_code == 202
    job = response.json
    assert job["kind"] == "video" and job["name"] == "视频.mp4"
    assert job["has_audio"] and job["fps"] == 2 and job["frames"] == 2
    assert job["original_url"] is None
    assert client.get(job["poster_url"]).mimetype == "image/jpeg"
    assert client.get(f"/api/jobs/{job['id']}/original").status_code == 409
    assert client.post(f"/api/jobs/{job['id']}/cancel").json["status"] == "cancelled"
    retry = client.post(f"/api/jobs/{job['id']}/retry")
    assert retry.json["status"] == "queued" and retry.json["cancel_requested"] is False


def test_reject_invalid_video_and_export_before_completion(client):
    response = client.post("/api/jobs", data={"file": (BytesIO(b"bad video"), "bad.mp4")})
    assert response.status_code == 400
    assert not web_app.jobs


def test_prepare_video_preserves_duration_audio_and_supports_range(client, clip):
    job = client.post("/api/jobs", data={"file": (BytesIO(clip.read_bytes()), "clip.mp4")}).json
    folder = web_app.STORE / job["id"]
    updates = []
    metadata = studio_video.prepare(folder / "source.mp4", folder / "original.mp4", job, updates.append, lambda: None)
    assert updates[-1] == 1 and metadata["has_audio"]
    assert metadata["duration"] == pytest.approx(1, abs=.1)
    web_app.update_job(job["id"], **metadata, preview_ready=True)
    response = client.get(f"/api/jobs/{job['id']}/original", headers={"Range": "bytes=0-99"})
    assert response.status_code == 206 and len(response.data) == 100
    assert client.post(f"/api/jobs/{job['id']}/export", json={"background": "ffffff"}).status_code == 409


def test_alpha_video_mp4_composite_keeps_audio_and_real_background(tmp_path):
    image = Image.new("RGBA", (32, 24), (255, 0, 0, 0))
    for y in range(8, 16):
        for x in range(12, 20):
            image.putpixel((x, y), (255, 0, 0, 255))
    image.save(tmp_path / "alpha.png")
    source = tmp_path / "foreground.webm"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-loop", "1", "-framerate", "2",
                    "-i", str(tmp_path / "alpha.png"), "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100",
                    "-t", "1", "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-auto-alt-ref", "0",
                    "-c:a", "libopus", str(source)], check=True)
    output = tmp_path / "output.mp4"
    studio_video.composite(source, output, studio_video.probe(source), "00ff00", lambda fraction: None)
    metadata = studio_video.probe(output)
    assert metadata["has_audio"] and (metadata["width"], metadata["height"]) == (32, 24)
    assert metadata["frames"] == 2 and metadata["duration"] == pytest.approx(1, abs=.1)
    frame = subprocess.check_output(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(output),
                                     "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-"])
    with Image.open(BytesIO(frame)) as actual:
        red, green, blue = actual.getpixel((2, 2))[:3]
        assert green > 220 and red < 30 and blue < 30
        assert actual.getpixel((16, 12))[0] > 200


def test_cancelled_ffmpeg_does_not_leave_a_process(tmp_path, clip):
    def cancelled():
        raise studio_video.Cancelled()
    with pytest.raises(studio_video.Cancelled):
        studio_video.prepare(clip, tmp_path / "cancel.mp4", studio_video.probe(clip), lambda fraction: None, cancelled)

"""Exercise uploads and exports without loading the real GPU model."""
from io import BytesIO
import json

from PIL import Image
import pytest

import web_app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(web_app, "STORE", tmp_path)
    monkeypatch.setattr(web_app, "jobs", {})
    monkeypatch.setattr(web_app.executor, "submit", lambda *args: None)
    web_app.app.config.update(TESTING=True)
    return web_app.app.test_client()


def image_bytes():
    buffer = BytesIO()
    Image.new("RGB", (32, 24), "green").save(buffer, "PNG")
    buffer.seek(0)
    return buffer


def test_upload_persists_normalized_image_and_safe_filename(client):
    response = client.post("/api/jobs", data={"image": (image_bytes(), "../../图片.png")})
    assert response.status_code == 202
    job = response.json
    assert job["name"] == "图片.png"
    assert (job["width"], job["height"]) == (32, 24)
    folder = web_app.STORE / job["id"]
    assert json.loads((folder / "job.json").read_text())["status"] == "queued"
    assert client.get(job["original_url"]).mimetype == "image/png"
    assert client.get(f"/api/jobs/{job['id']}/download").status_code == 409


def test_invalid_file_and_external_origin_are_rejected(client):
    assert client.post("/api/jobs", data={"image": (BytesIO(b"not an image"), "bad.png")}).status_code == 400
    assert client.post("/api/example", headers={"Origin": "https://example.com"}).status_code == 403
    assert client.post("/api/jobs", data={}).status_code == 400


def test_download_preserves_alpha_and_composites_color_at_original_size(client):
    job = client.post("/api/jobs", data={"image": (image_bytes(), "test.png")}).json
    foreground = Image.new("RGBA", (32, 24), (255, 0, 0, 0))
    foreground.putpixel((0, 0), (255, 0, 0, 255))
    foreground.save(web_app.STORE / job["id"] / "foreground.png")
    web_app.update_job(job["id"], status="complete", seconds=0.5)
    path = f"/api/jobs/{job['id']}/download"
    transparent = client.get(path)
    assert "attachment" in transparent.headers["Content-Disposition"]
    with Image.open(BytesIO(transparent.data)) as image:
        assert image.mode == "RGBA"
        assert image.size == (32, 24)
        assert image.getpixel((1, 1))[3] == 0
    with Image.open(BytesIO(client.get(path + "?background=00ff00").data)) as image:
        assert image.size == (32, 24)
        assert image.getpixel((1, 1)) == (0, 255, 0)
        assert image.getpixel((0, 0)) == (255, 0, 0)
    assert client.get(path + "?background=invalid").status_code == 400


def test_restart_retains_results_and_marks_interrupted_jobs(client):
    job = client.post("/api/jobs", data={"image": (image_bytes(), "test.png")}).json
    web_app.jobs.clear()
    web_app.restore_jobs()
    assert client.get("/api/jobs").json["jobs"][0]["status"] == "error"
    assert client.post(f"/api/jobs/{job['id']}/retry").json["status"] == "queued"
    assert client.post(f"/api/jobs/{job['id']}/retry").status_code == 409

"""A loopback-only web studio for the installed BEN3 model."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
import logging
import os
from pathlib import Path
import re
import shutil
import subprocess
import threading
from time import perf_counter, time
from urllib.error import URLError
from urllib.request import urlopen
import uuid
import webbrowser

os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

from flask import Flask, abort, jsonify, request, send_file, send_from_directory
from PIL import Image, ImageOps, UnidentifiedImageError
from werkzeug.exceptions import RequestEntityTooLarge
import studio_video

ROOT = Path(__file__).resolve().parent
STORE = ROOT / "outputs" / "studio"
app = Flask(__name__, static_folder=str(ROOT / "web"), static_url_path="/static")
app.config.update(MAX_CONTENT_LENGTH=1025 * 1024 * 1024, TRUSTED_HOSTS=["127.0.0.1", "localhost"])
executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ben3-inference")
export_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ben3-export")
lock = threading.RLock()
jobs: dict[str, dict] = {}
exports: dict[str, dict] = {}
model = None
device = ""
log = logging.getLogger("ben3-studio")


def restore_jobs() -> None:
    if not STORE.exists():
        return
    for path in STORE.glob("*/job.json"):
        try:
            job = json.loads(path.read_text())
            if not re.fullmatch(r"[0-9a-f]{32}", job["id"]):
                continue
            job.setdefault("kind", "image")
            job.setdefault("progress", 100 if job["status"] == "complete" else 0)
            if job["status"] in {"queued", "processing"}:
                job.update(status="error", message="服务已重新启动，请点击重试。")
                path.write_text(json.dumps(job, ensure_ascii=False))
            jobs[job["id"]] = job
        except (ValueError, KeyError, OSError):
            log.warning("Skipping unreadable job metadata: %s", path)


def update_job(job_id: str, **changes) -> None:
    with lock:
        jobs[job_id].update(changes)
        temporary = STORE / job_id / "job.json.tmp"
        temporary.write_text(json.dumps(jobs[job_id], ensure_ascii=False))
        temporary.replace(STORE / job_id / "job.json")


def public_job(job: dict) -> dict:
    result = dict(job)
    video = job.get("kind") == "video"
    result["original_url"] = f"/api/jobs/{job['id']}/original" if not video or job.get("preview_ready") else None
    result["poster_url"] = f"/api/jobs/{job['id']}/poster" if video else result["original_url"]
    result["result_url"] = f"/api/jobs/{job['id']}/result" if job["status"] == "complete" else None
    return result


def process_job(job_id: str) -> None:
    global model, device
    try:
        if jobs[job_id].get("cancel_requested"):
            raise studio_video.Cancelled()
        update_job(job_id, status="processing", message="正在准备模型…" if model is None else "正在去除背景…")
        import torch
        from ben3 import BEN3

        if model is None:
            device = "mps" if torch.backends.mps.is_available() else "cpu"
            model = BEN3(str(ROOT / "models" / "ben3.pth"), device=device, use_fp16=False)
        update_job(job_id, message="正在去除背景…")
        started = perf_counter()
        folder = STORE / job_id
        if jobs[job_id].get("kind") == "video":
            process_video(job_id)
            return
        with Image.open(folder / "original.png") as image:
            try:
                foreground, mask = model.inference(image)
            except RuntimeError:
                if device != "mps":
                    raise
                log.exception("MPS inference failed; retrying this image on CPU")
                update_job(job_id, message="正在用兼容模式处理…")
                model.cpu()
                torch.mps.empty_cache()
                device = "cpu"
                foreground, mask = model.inference(image)
            foreground.save(folder / "foreground.png")
            mask.save(folder / "mask.png")
        update_job(job_id, status="complete", progress=100, message="处理完成", seconds=round(perf_counter() - started, 2))
    except studio_video.Cancelled:
        update_job(job_id, status="cancelled", message="已停止处理，可重新开始。")
    except Exception:
        log.exception("Media processing failed: %s", job_id)
        update_job(job_id, status="error", message="处理未完成，请重试或转换素材格式。")


def process_video(job_id):
    global device
    folder = STORE / job_id
    job = jobs[job_id]
    started = perf_counter()

    def check_cancel():
        if jobs[job_id].get("cancel_requested"):
            raise studio_video.Cancelled()

    def prep_progress(fraction):
        update_job(job_id, progress=round(fraction * 10, 1), message="正在准备视频预览…")

    check_cancel()
    if not job.get("preview_ready"):
        metadata = studio_video.prepare(folder / job["source_file"], folder / "original.mp4", job, prep_progress, check_cancel)
        update_job(job_id, **metadata, preview_ready=True)
    check_cancel()
    last_update = 0.0

    def progress(processed, total):
        nonlocal last_update
        check_cancel()
        if perf_counter() - last_update < .4 and processed != total:
            return
        last_update = perf_counter()
        fraction = min(1, processed / max(1, total))
        update_job(job_id, progress=round(10 + fraction * 85, 1), processed_frames=processed,
                   total_frames=total, message=f"正在抠像：{processed} / {total} 帧")

    try:
        model.segment_video(folder / "original.mp4", folder / "foreground.webm", batch=1,
                            webm=True, print_frames_processed=False, add_audio=True, progress_callback=progress)
    except RuntimeError:
        if device != "mps":
            raise
        import torch
        model.cpu()
        torch.mps.empty_cache()
        device = "cpu"
        check_cancel()
        update_job(job_id, progress=10, message="正在用兼容模式重新处理视频…")
        model.segment_video(folder / "original.mp4", folder / "foreground.webm", batch=1,
                            webm=True, print_frames_processed=False, add_audio=True, progress_callback=progress)
    check_cancel()
    update_job(job_id, status="complete", progress=100, message="视频抠像完成", seconds=round(perf_counter() - started, 2))


def check_queue():
    if sum(j["status"] in {"queued", "processing"} for j in jobs.values()) >= 20:
        abort(429, description="待处理素材较多，请等当前任务完成后再添加。")


def create_job(image: Image.Image, name: str, source_bytes: int = 0) -> dict:
    with lock:
        check_queue()
        job_id = uuid.uuid4().hex
        folder = STORE / job_id
        folder.mkdir(parents=True)
        image.save(folder / "original.png")
        job = dict(id=job_id, name=name, kind="image", progress=0, width=image.width, height=image.height,
                   size=source_bytes, status="queued", message="等待处理…", created=time(), seconds=None)
        jobs[job_id] = job
        update_job(job_id)
        executor.submit(process_job, job_id)
        return public_job(job)


def create_video(file, name):
    with lock:
        check_queue()
        job_id = uuid.uuid4().hex
        folder = STORE / job_id
        folder.mkdir(parents=True)
    source = folder / f"source{Path(name).suffix.lower()}"
    try:
        with source.open("wb") as destination:
            size = 0
            while chunk := file.stream.read(1024 * 1024):
                size += len(chunk)
                if size > 1024 * 1024 * 1024:
                    raise RequestEntityTooLarge()
                destination.write(chunk)
        metadata = studio_video.probe(source)
        studio_video.poster(source, folder / "poster.jpg")
    except RequestEntityTooLarge:
        shutil.rmtree(folder)
        raise
    except (ValueError, OSError, subprocess.SubprocessError, KeyError):
        shutil.rmtree(folder)
        abort(400, description="无法读取视频，请使用可播放的 MP4、MOV、WebM、MKV 或 AVI。")
    with lock:
        job = dict(id=job_id, name=name, kind="video", progress=0, size=size,
                   source_file=source.name, status="queued", message="等待视频处理…", created=time(),
                   seconds=None, preview_ready=False, **metadata)
        jobs[job_id] = job
        update_job(job_id)
        executor.submit(process_job, job_id)
        return public_job(job)


@app.before_request
def check_local_origin():
    if request.method == "POST":
        origin = request.headers.get("Origin")
        if origin and origin != request.host_url.rstrip("/"):
            abort(403, description="请从本地 BEN3 页面提交素材。")


@app.after_request
def response_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    if request.path.startswith("/api/") and response.mimetype == "application/json":
        response.headers["Cache-Control"] = "no-store"
    return response


@app.errorhandler(RequestEntityTooLarge)
def too_large(error):
    return jsonify(error="图片不能超过 30 MB，视频不能超过 1 GB。"), 413


@app.errorhandler(400)
@app.errorhandler(403)
@app.errorhandler(404)
@app.errorhandler(409)
@app.errorhandler(429)
def api_error(error):
    return jsonify(error=error.description), error.code


@app.get("/")
def index():
    return send_from_directory(ROOT / "web", "index.html")


@app.get("/api/health")
def health():
    return jsonify(service="ben3-studio", model_ready=model is not None)


@app.get("/api/jobs")
def list_jobs():
    with lock:
        ordered = sorted(jobs.values(), key=lambda j: j["created"], reverse=True)[:60]
        return jsonify(jobs=[public_job(j) for j in ordered])


@app.post("/api/jobs")
def upload():
    file = request.files.get("file") or request.files.get("image")
    if not file or not file.filename:
        abort(400, description="请选择图片或视频。")
    name = Path(file.filename.replace("\\", "/")).name.replace("\x00", "")[:200] or "image.png"
    if Path(name).suffix.lower() in {".mp4", ".mov", ".webm", ".mkv", ".avi", ".m4v"}:
        return jsonify(create_video(file, name)), 202
    raw = file.read(30 * 1024 * 1024 + 1)
    if len(raw) > 30 * 1024 * 1024:
        raise RequestEntityTooLarge()
    try:
        with Image.open(BytesIO(raw)) as source:
            if source.format not in {"PNG", "JPEG", "WEBP", "BMP", "TIFF"}:
                abort(400, description="请使用 PNG、JPEG、WebP、BMP 或 TIFF 图片。")
            if source.width * source.height > 40_000_000:
                abort(400, description="图片过大，请缩小到 4000 万像素以内。")
            image = ImageOps.exif_transpose(source).convert("RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        abort(400, description="无法读取此图片，请换一张图片或转换为 PNG / JPEG。")
    return jsonify(create_job(image, name, len(raw))), 202


@app.post("/api/example")
def example():
    path = ROOT / "examples" / "sample.jpg"
    with Image.open(path) as image:
        return jsonify(create_job(image.convert("RGB"), "示例 · 骑行者.jpg", path.stat().st_size)), 202


@app.get("/example.jpg")
def sample():
    return send_file(ROOT / "examples" / "sample.jpg", max_age=86400)


def get_job(job_id: str) -> dict:
    with lock:
        job = jobs.get(job_id)
        if not job:
            abort(404, description="找不到这张图片，请重新上传。")
        return dict(job)


@app.post("/api/jobs/<job_id>/retry")
def retry(job_id):
    with lock:
        job = get_job(job_id)
        if job["status"] not in {"error", "cancelled"}:
            abort(409, description="此素材正在处理或已完成。")
        check_queue()
        update_job(job_id, status="queued", progress=0, cancel_requested=False, message="等待重新处理…")
        executor.submit(process_job, job_id)
    return jsonify(public_job(jobs[job_id])), 202


@app.post("/api/jobs/<job_id>/cancel")
def cancel(job_id):
    with lock:
        job = get_job(job_id)
        if job.get("kind") != "video" or job["status"] not in {"queued", "processing"}:
            abort(409, description="此任务无法停止。")
        update_job(job_id, cancel_requested=True, message="正在停止…")
        if job["status"] == "queued":
            update_job(job_id, status="cancelled", message="已停止处理，可重新开始。")
    return jsonify(public_job(jobs[job_id]))


@app.get("/api/jobs/<job_id>/<kind>")
def image_file(job_id, kind):
    job = get_job(job_id)
    if kind not in {"original", "result", "download", "poster"}:
        abort(404)
    if kind == "poster":
        return send_file(STORE / job_id / "poster.jpg", max_age=86400) if job.get("kind") == "video" else send_file(STORE / job_id / "original.png", max_age=86400)
    if kind not in {"original", "poster"} and job["status"] != "complete":
        abort(409, description="素材尚未处理完成。")
    if job.get("kind") == "video":
        if kind == "original" and not job.get("preview_ready"):
            abort(409, description="正在准备视频预览。")
        path = STORE / job_id / ("original.mp4" if kind == "original" else "foreground.webm")
        if kind == "download":
            return send_file(path, as_attachment=True, download_name=f"{Path(job['name']).stem}_foreground.webm")
        return send_file(path, conditional=True, max_age=86400)
    path = STORE / job_id / ("original.png" if kind == "original" else "foreground.png")
    if kind != "download":
        return send_file(path, max_age=86400)
    download_name = f"{Path(job['name']).stem}_foreground.png"
    background = request.args.get("background", "transparent")
    if background == "transparent":
        return send_file(path, as_attachment=True, download_name=download_name)
    if not re.fullmatch(r"[0-9a-fA-F]{6}", background):
        abort(400, description="背景颜色无效。")
    with Image.open(path) as foreground:
        base = Image.new("RGBA", foreground.size, f"#{background}")
        composite = Image.alpha_composite(base, foreground).convert("RGB")
        buffer = BytesIO()
        composite.save(buffer, format="PNG")
    buffer.seek(0)
    return send_file(buffer, mimetype="image/png", as_attachment=True, download_name=download_name)


def run_export(job_id, background, key):
    try:
        job = get_job(job_id)
        folder = STORE / job_id
        target = folder / f"background_{background}.mp4"
        def progress(fraction):
            with lock:
                exports[key].update(progress=round(fraction * 100), message="正在合成背景和编码 MP4…")
        studio_video.composite(folder / "foreground.webm", target, job, background, progress)
        with lock:
            exports[key].update(status="complete", progress=100, message="导出完成")
    except Exception:
        log.exception("Video export failed: %s", key)
        with lock:
            exports[key].update(status="error", message="MP4 导出失败，请重试。")


@app.post("/api/jobs/<job_id>/export")
def video_export(job_id):
    job = get_job(job_id)
    if job.get("kind") != "video" or job["status"] != "complete":
        abort(409, description="请等待视频抠像完成。")
    payload = request.get_json(silent=True)
    background = payload.get("background", "") if isinstance(payload, dict) else ""
    if not isinstance(background, str) or not re.fullmatch(r"[0-9a-fA-F]{6}", background):
        abort(400, description="MP4 需要选择一个纯色背景。")
    background = background.lower()
    key = f"{job_id}:{background}"
    with lock:
        if (STORE / job_id / f"background_{background}.mp4").exists():
            exports[key] = dict(status="complete", progress=100, message="导出完成")
        elif key not in exports or exports[key]["status"] == "error":
            exports[key] = dict(status="processing", progress=0, message="等待导出…")
            export_executor.submit(run_export, job_id, background, key)
        return jsonify(**exports[key], url=f"/api/jobs/{job_id}/exports/{background}")


@app.get("/api/jobs/<job_id>/exports/<background>")
def export_file(job_id, background):
    job = get_job(job_id)
    if not re.fullmatch(r"[0-9a-f]{6}", background):
        abort(404)
    path = STORE / job_id / f"background_{background}.mp4"
    if request.args.get("download") == "1":
        if not path.exists():
            abort(409, description="MP4 尚未导出完成。")
        return send_file(path, as_attachment=True, download_name=f"{Path(job['name']).stem}_foreground_{background}.mp4")
    with lock:
        state = exports.get(f"{job_id}:{background}")
        if state is None:
            state = dict(status="complete" if path.exists() else "error", progress=100 if path.exists() else 0,
                         message="导出完成" if path.exists() else "导出任务不存在，请重新导出。")
        return jsonify(**state)


restore_jobs()


def main():
    parser = argparse.ArgumentParser(description="BEN3 本地网页工作台")
    parser.add_argument("--port", type=int, default=7863)
    parser.add_argument("--open", action="store_true", help="自动打开浏览器")
    args = parser.parse_args()
    url = f"http://127.0.0.1:{args.port}"
    try:
        with urlopen(f"{url}/api/health", timeout=1) as response:
            running = json.load(response).get("service") == "ben3-studio"
    except (URLError, OSError, ValueError):
        running = False
    if running:
        print(f"BEN3 工作台已在运行：{url}", flush=True)
        if args.open:
            webbrowser.open(url)
        return
    logging.basicConfig(level=logging.INFO)
    print(f"\nBEN3 工作台：{url}\n保持此窗口打开；按 Control+C 停止服务。\n", flush=True)
    if args.open:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    app.run(host="127.0.0.1", port=args.port, debug=False, threaded=True, use_reloader=False)


if __name__ == "__main__":
    main()

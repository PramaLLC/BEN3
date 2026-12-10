"""FFmpeg preparation and exports for the local BEN3 video workspace."""
from __future__ import annotations

from fractions import Fraction
import json
import math
from pathlib import Path
import subprocess
from time import monotonic


class Cancelled(Exception):
    pass


def probe(path: Path) -> dict:
    result = subprocess.run([
        "ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path),
    ], capture_output=True, text=True, timeout=30, check=True)
    data = json.loads(result.stdout)
    video = next((s for s in data.get("streams", []) if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")), None)
    if video is None:
        raise ValueError("视频中没有可读取的画面。")
    width, height = int(video["width"]), int(video["height"])
    try:
        fps = float(Fraction(video.get("avg_frame_rate", "0/1")))
    except (ValueError, ZeroDivisionError):
        fps = 0
    if not math.isfinite(fps) or fps <= 0:
        fps = 30.0
    duration = float(video.get("duration") or data.get("format", {}).get("duration") or 0)
    if width <= 0 or height <= 0 or width * height > 40_000_000 or not math.isfinite(duration) or duration <= 0:
        raise ValueError("无法确定视频尺寸或时长，请转换为 MP4 后重试。")
    frame_count = str(video.get("nb_frames") or "")
    return dict(width=width, height=height, fps=fps, duration=duration,
                frames=int(frame_count) if frame_count.isdigit() else round(duration * fps),
                has_audio=any(s.get("codec_type") == "audio" for s in data.get("streams", [])))


def ffmpeg(command: list[str], duration: float, progress=None, check_cancel=None) -> None:
    # Read actual FFmpeg timestamps, and keep stderr off the pipe to avoid deadlocks.
    import tempfile
    with tempfile.TemporaryFile(mode="w+t") as errors:
        process = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-progress", "pipe:1", "-nostats", *command],
                                   stdout=subprocess.PIPE, stderr=errors, text=True)
        last_update = 0.0
        try:
            for line in process.stdout:
                if check_cancel:
                    check_cancel()
                if line.startswith("out_time_us=") and progress:
                    value = line.strip().partition("=")[2]
                    if value.lstrip("-").isdigit() and monotonic() - last_update > .4:
                        progress(min(.99, max(0, int(value) / 1_000_000 / max(duration, .001))))
                        last_update = monotonic()
            if process.wait() != 0:
                errors.seek(0)
                raise RuntimeError(errors.read()[-2000:] or "FFmpeg 未完成视频处理。")
            if check_cancel:
                check_cancel()
            if progress:
                progress(1.0)
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
            process.stdout.close()


def poster(source: Path, target: Path):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(source),
                    "-frames:v", "1", "-vf", "scale=320:320:force_original_aspect_ratio=decrease", "-q:v", "3", str(target)],
                   capture_output=True, check=True, timeout=30)


def prepare(source: Path, target: Path, metadata: dict, progress, check_cancel) -> dict:
    ffmpeg(["-i", str(source), "-map", "0:v:0", "-map", "0:a:0?",
            "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-r", str(metadata["fps"]), "-fps_mode", "cfr",
            "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-movflags", "+faststart", str(target)], metadata["duration"], progress, check_cancel)
    return probe(target)


def composite(source: Path, target: Path, metadata: dict, background: str, progress):
    # libvpx is explicit: FFmpeg's native VP9 decoder would discard alpha.
    temporary = target.with_name(f"{target.stem}.partial.mp4")
    ffmpeg(["-f", "lavfi", "-i", f"color=c=0x{background}:s={metadata['width']}x{metadata['height']}:r={metadata['fps']}",
            "-c:v", "libvpx-vp9", "-i", str(source),
            "-filter_complex", "[1:v]setpts=PTS-STARTPTS[fg];[0:v][fg]overlay=eof_action=repeat:format=auto[v]",
            "-map", "[v]", "-map", "1:a:0?", "-c:v", "libx264", "-preset", "fast", "-crf", "18",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-t", str(metadata["duration"]), "-movflags", "+faststart", str(temporary)],
           metadata["duration"], progress)
    temporary.replace(target)

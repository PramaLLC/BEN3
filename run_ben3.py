"""Local BEN3 runner for this Mac. Model weights stay on disk."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
from time import perf_counter

os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")

ROOT = Path(__file__).resolve().parent
VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"}


def unused_output(folder: Path, stem: str, suffix: str) -> Path:
    candidate = folder / f"{stem}_foreground{suffix}"
    index = 2
    while candidate.exists():
        candidate = folder / f"{stem}_foreground_{index}{suffix}"
        index += 1
    return candidate


def main() -> int:
    parser = argparse.ArgumentParser(description="BEN3 本地图片 / 视频抠背景")
    parser.add_argument("inputs", nargs="+", type=Path, help="图片或视频，可一次提供多个文件")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "outputs")
    parser.add_argument("--device", choices=["auto", "mps", "cpu"], default="auto")
    parser.add_argument("--image-size", type=int, choices=[256, 512, 768, 1024], default=1024)
    args = parser.parse_args()
    for path in args.inputs:
        if not path.is_file():
            parser.error(f"文件不存在：{path}")
    weights = ROOT / "models" / "ben3.pth"
    if not weights.is_file():
        parser.error(f"找不到模型：{weights}")

    import torch
    from PIL import Image
    from ben3 import BEN3

    device = args.device
    if device == "auto":
        device = "mps" if torch.backends.mps.is_available() else "cpu"
    print(f"正在加载模型，使用 {'Apple GPU' if device == 'mps' else 'CPU'}…", flush=True)
    model = BEN3(str(weights), device=device, image_size=args.image_size, use_fp16=False)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    failed = 0
    for path in args.inputs:
        started = perf_counter()
        video = path.suffix.lower() in VIDEO_EXTENSIONS
        output = unused_output(args.output_dir, path.stem, ".webm" if video else ".png")
        try:
            if video:
                model.segment_video(str(path), output_path=str(output), batch=1, webm=True, add_audio=True)
            else:
                with Image.open(path) as image:
                    try:
                        foreground, _ = model.inference(image)
                    except RuntimeError:
                        if args.device != "auto" or model.device.type != "mps":
                            raise
                        print("此图片的 GPU 推理失败，正在用 CPU 重试…", flush=True)
                        model.cpu()
                        torch.mps.empty_cache()
                        foreground, _ = model.inference(image)
                    foreground.save(output)
            print(f"完成：{output}（{perf_counter() - started:.1f} 秒）", flush=True)
        except Exception as error:
            failed += 1
            print(f"处理失败：{path.name}：{error}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())

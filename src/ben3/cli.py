from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image
import torch

from .model import BEN3


def _load_model(args):
    if args.weights and Path(args.weights).suffix.lower() == ".onnx":
        from .onnx import BEN3ONNX

        if args.compile:
            raise SystemExit("--compile applies only to PyTorch weights.")
        return BEN3ONNX(args.weights, device=args.device)

    kwargs = {
        "image_size": args.image_size,
        "device": args.device,
        "use_fp16": not args.no_fp16,
        "compile_model": args.compile,
    }
    if args.weights:
        return BEN3(checkpoint_path=args.weights, **kwargs)
    if args.repo_id:
        return BEN3.from_pretrained(args.repo_id, filename=args.filename, **kwargs)
    raise SystemExit("Provide either --weights PATH or --repo-id ORG/REPO.")


def main():
    parser = argparse.ArgumentParser(prog="ben3", description="BEN3 background removal")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--weights", type=str, default=None, help="Path to .safetensors, .pth, or .onnx weights")
    common.add_argument("--repo-id", type=str, default=None, help="Hugging Face model repo")
    common.add_argument("--filename", type=str, default=None)
    common.add_argument("--device", type=str, default="cuda" if torch.cuda.is_available() else "cpu")
    common.add_argument("--image-size", type=int, default=1024)
    common.add_argument("--no-fp16", action="store_true")
    common.add_argument("--compile", action="store_true")

    sub = parser.add_subparsers(dest="command", required=True)

    image_parser = sub.add_parser("image", parents=[common], help="Remove an image background")
    image_parser.add_argument("input")
    image_parser.add_argument("output")
    image_parser.add_argument("--mask", default=None, help="Optional mask output path")

    image_parser.add_argument("--hypothesis", type=int, choices=range(3))

    video_parser = sub.add_parser("video", parents=[common], help="Segment a video")
    video_parser.add_argument("input")
    video_parser.add_argument("output")
    video_parser.add_argument("--batch", type=int, default=4)
    video_parser.add_argument("--fps", type=float, default=None)
    video_parser.add_argument("--webm", action="store_true", help="Write transparent VP9 WebM")
    video_parser.add_argument("--background", nargs=3, type=int, metavar=("R", "G", "B"), default=(0, 255, 0))
    video_parser.add_argument("--no-audio", action="store_true")
    video_parser.add_argument("--quiet", action="store_true")

    args = parser.parse_args()
    model = _load_model(args)

    if args.command == "image":
        image = Image.open(args.input)
        foreground, mask = model.inference(image, hypothesis=args.hypothesis)
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        foreground.save(args.output)
        if args.mask:
            Path(args.mask).parent.mkdir(parents=True, exist_ok=True)
            mask.save(args.mask)
        return

    model.segment_video(
        video_path=args.input,
        output_path=args.output,
        fps=args.fps,
        batch=args.batch,
        print_frames_processed=not args.quiet,
        webm=args.webm,
        rgb_value=tuple(args.background),
        add_audio=not args.no_audio,
    )


if __name__ == "__main__":
    main()

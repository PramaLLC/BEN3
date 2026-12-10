"""BEN3 ONNX export and inference with ONNX Runtime."""

from __future__ import annotations

import argparse
from pathlib import Path

import torch
from torch import nn

from .model import BEN3, _BEN3Inference


class _ExportModel(nn.Module):
    def __init__(self, ben3):
        super().__init__()
        self.model = ben3.model
        self.register_buffer("mean", ben3._imagenet_mean)
        self.register_buffer("std", ben3._imagenet_std)

    def forward(self, images):
        logits, scores = self.model((images - self.mean) / self.std)
        return logits.sigmoid(), scores


def export_onnx(checkpoint_path, output_path, image_size=1024):
    """Export an FP32 model with fixed spatial dimensions and a dynamic batch."""
    if image_size <= 0 or image_size % 16:
        raise ValueError("ONNX image_size must be a positive multiple of 16")
    ben3 = BEN3(checkpoint_path, image_size=image_size, device="cpu")
    graph = _ExportModel(ben3).eval()
    with torch.no_grad():
        torch.onnx.export(
            graph,
            (torch.zeros(1, 3, image_size, image_size),),
            str(output_path),
            input_names=["images"],
            output_names=["masks", "scores"],
            dynamic_axes={
                "images": {0: "batch"},
                "masks": {0: "batch"},
                "scores": {0: "batch"},
            },
            opset_version=17,
            dynamo=False,
        )


class BEN3ONNX(_BEN3Inference):
    """Run a BEN3 ONNX graph with the same image and video helpers as BEN3."""

    def __init__(self, model_path, device="cpu"):
        import onnxruntime as ort

        device = torch.device(device)
        if device.type == "cpu":
            providers = ["CPUExecutionProvider"]
        elif device.type == "cuda":
            if "CUDAExecutionProvider" not in ort.get_available_providers():
                raise RuntimeError("Install onnxruntime-gpu with working CUDA support")
            providers = [
                ("CUDAExecutionProvider", {"device_id": device.index or 0}),
                "CPUExecutionProvider",
            ]
        else:
            raise ValueError("ONNX inference supports cpu and cuda devices")

        self.session = ort.InferenceSession(str(model_path), providers=providers)
        if device.type == "cuda" and "CUDAExecutionProvider" not in self.session.get_providers():
            raise RuntimeError("ONNX Runtime could not initialize its CUDA provider")
        _, channels, height, width = self.session.get_inputs()[0].shape
        if channels != 3 or not isinstance(height, int) or height != width:
            raise ValueError("Expected a BEN3 ONNX graph with fixed square RGB input")
        self.image_size = height

    def predict_hypotheses(self, image_batch):
        if image_batch.ndim != 4 or image_batch.shape[1:] != (3, self.image_size, self.image_size):
            raise ValueError(f"Expected images shaped [B,3,{self.image_size},{self.image_size}]")
        images = image_batch.detach().to(device="cpu", dtype=torch.float32).contiguous().numpy()
        masks, scores = self.session.run(["masks", "scores"], {"images": images})
        return torch.from_numpy(masks), torch.from_numpy(scores)


def main():
    parser = argparse.ArgumentParser(description="Export a BEN3 checkpoint to ONNX")
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--image-size", type=int, default=1024)
    args = parser.parse_args()
    export_onnx(args.checkpoint, args.output, args.image_size)


if __name__ == "__main__":
    main()

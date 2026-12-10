"""Convert a BEN3 PyTorch state dictionary without changing its tensor values."""

import argparse
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import torch
from safetensors.torch import save_file


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.suffix != ".safetensors":
        parser.error("output must end in .safetensors")
    if args.output.exists():
        parser.error(f"output already exists: {args.output}")
    weights = torch.load(args.checkpoint, map_location="cpu", weights_only=True)
    with TemporaryDirectory(dir=args.output.parent) as directory:
        temporary = Path(directory) / args.output.name
        save_file(
            {name: tensor.contiguous() for name, tensor in weights.items()},
            temporary,
            metadata={"format": "pt"},
        )
        os.link(temporary, args.output)


if __name__ == "__main__":
    main()

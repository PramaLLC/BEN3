

# BEN3: Background Erase Network

## 本机网页使用（Mac）

### 双击启动（推荐）

1. 连接存放项目的外置硬盘，打开项目文件夹：
   ```text
   /Volumes/DOUG2TSSD/项目/个人项目/插件开发/ben3
   ```
2. 双击 [启动网页.command](启动网页.command)，浏览器会自动打开本地工作台。
3. 如果浏览器没有自动打开，在浏览器地址栏输入：**[http://127.0.0.1:7863](http://127.0.0.1:7863)**。

使用期间保持启动时弹出的终端窗口打开。若提示“工作台已在运行”，直接进入上述网址即可。

### 从终端手动启动

打开 macOS“终端”，复制并运行：

```bash
cd "/Volumes/DOUG2TSSD/项目/个人项目/插件开发/ben3"
.venv/bin/python web_app.py --open
```

命令会启动服务并打开浏览器。若只想启动服务、之后自行打开网页，去掉 `--open`：

```bash
.venv/bin/python web_app.py
```

以上命令使用项目已经安装好的 Python 环境，无需另外激活虚拟环境或重新安装依赖。

### 使用与停止

- **处理图片**：选择或拖入图片，等待自动抠图；可切换原图对比、选择背景，再点击“下载 PNG”。支持多张图片依次处理。
- **放大查看细节**：使用画布下方的缩放按钮、比例菜单或滚轮缩放，按住图片拖动平移。“1:1”显示实际像素，“适应”或双击画布恢复完整预览；对比模式拖动圆形分隔把手。
- **结果位置**：下载文件保存在浏览器的下载目录；原图、透明结果与处理记录自动保存在项目的 `outputs/studio` 文件夹，重启后仍可查看。
- **停止服务**：在运行服务的终端窗口中按 **Control+C**。仅关闭网页不会停止服务。
- **下次使用**：重新双击启动文件或运行上述命令，再访问本地网址。首次处理会加载模型，图片全程在本机处理，无需联网。

网页采用与 `green-screen-gpu-demo` 一致的深色三栏布局：左侧素材列表、中间画布、右侧导出设置。页面随浏览器宽度伸缩；背景预设和自定义颜色统一位于画布顶部。亮色 / 暗色棋盘格都导出透明 PNG。界面规范见 [web/UI.md](web/UI.md)。

### 在网页处理视频

1. 点击左侧“添加素材”或拖入 MP4、MOV、WebM、MKV、AVI、M4V 视频，单个最大 1 GB。
2. 等待逐帧抠像；右侧显示处理进度，可停止后重新处理。完成后可播放、定位时间、缩放和对比原片。
3. 选择亮色 / 暗色棋盘格，下载带透明通道的 **WebM**；选择黑白或自定义纯色背景，点击“导出 MP4”。两种视频输出均保留原片音频。

视频逐帧处理，耗时随帧数增加。首次准备会生成可供浏览器播放的原片预览；奇数尺寸视频会补齐到偶数尺寸。透明 WebM 需要支持 VP9 Alpha 的浏览器或编辑软件。视频按上传后的完整时长处理，不提供剪辑功能。

更多用法见 [使用说明.md](使用说明.md)。

---

[![arXiv](https://img.shields.io/badge/arXiv-2611.38399-b31b1b.svg)](https://arxiv.org/abs/2611.38399)
[![GitHub](https://img.shields.io/badge/GitHub-BEN3-black.svg)](https://github.com/PramaLLC/BEN3/)
[![Website](https://img.shields.io/badge/Website-backgrounderase.com-104233)](https://backgrounderase.com/)
[![API](https://img.shields.io/badge/API-Get%20Started-blue.svg)](https://backgrounderase.com/docs)
[![Hugging Face Space](https://img.shields.io/badge/🤗%20Hugging%20Face-Try%20Demo-yellow.svg)](https://huggingface.co/spaces/PramaLLC/BEN3)

BEN3 (Background Erase Network) is our next-generation image and video background removal model, developed by BackgroundErase / Prama LLC.

Built on multi-hypothesis segmentation and a DINOv3 visual encoder, BEN3 is designed for high-quality foreground segmentation, fine-detail preservation, and efficient image and video processing. It supports single-image inference, batched image processing, transparent video generation, and background replacement.


## Image Background Removal Demo

<p align="center">
  <img src="assets/BEN3-sheet-2.jpeg" width="50%" alt="BEN3 Image Background Removal Results">
</p>

Try the full BEN3 model directly at [backgrounderase.com](https://backgrounderase.com/).

## Video Background Removal Demo

BEN3 supports transparent video output and background replacement.

<p align="center">
  <a href="https://www.youtube.com/watch?v=zXS0MacHUfs">
    <img src="https://img.youtube.com/vi/zXS0MacHUfs/maxresdefault.jpg" width="65%" alt="BEN3 Video Background Removal Demo">
  </a>
</p>
*Click the image above to watch BEN3 in action.*


## Model Access

BEN3 is available in two versions:

### BEN3 — Open Model

This repository contains the BEN3 multi-hypothesis generator, including the model weights, inference code, and support for image and video background removal.

### BEN3 — Full Commercial Model

Our full commercial model incorporates the proprietary multi-hypothesis fusion network, delivering enhanced segmentation quality, boundary refinement, and fine-detail preservation.

The full model is available through:

- **Web Demo:** Try BEN3 directly at [backgrounderase.com](https://backgrounderase.com/).
- **API:** Integrate the full BEN3 model into your applications and production workflows. See the [API documentation](https://backgrounderase.com/docs).
- **On-Device Licensing:** Deploy the full model within your own infrastructure or applications.
- **Enterprise API Access:** Custom pricing, high-volume processing, and enterprise-level integration.

For on-device licensing, self-hosted deployments, or enterprise API access, contact [sales@backgrounderase.com](mailto:sales@backgrounderase.com).

The fusion network is not included in the public release.

## Quick Start

### From the GitHub Python package

```bash
pip install git+https://github.com/PramaLLC/BEN3.git
```

Then load the model directly from this Hugging Face repository:

```python
from PIL import Image
from ben3 import BEN3

model = BEN3.from_pretrained(
    "PramaLLC/BEN3",
    device="cuda",
)

foreground, mask = model.inference(Image.open("input.jpg"))
foreground.save("foreground.png")
mask.save("mask.png")
```

### Directly from this repository

Clone/download the model repository, install `requirements.txt`, then:

```python
from PIL import Image
from ben3 import BEN3

model = BEN3("ben3.safetensors", device="cuda")
foreground, mask = model.inference(Image.open("input.jpg"))
foreground.save("foreground.png")
```

`from_pretrained` prefers `ben3.safetensors` and falls back to `ben3.pth` when safetensors is unavailable in the model repo. You can also pass `ben3.pth` directly to `BEN3`.

## ONNX Runtime

Download `ben3.onnx` from the [Hugging Face model repo](https://huggingface.co/PramaLLC/BEN3). From this checkout, install the ONNX dependencies and run inference.

```bash
pip install '.[onnx]'
ben3 image input.jpg foreground.png --weights ben3.onnx --device cpu
```

The FP32 graph takes a dynamic batch of 1024×1024 RGB images in `[B, 3, H, W]` format scaled to `[0, 1]`. It returns three foreground masks and their ranking logits. For CUDA, install `onnxruntime-gpu` in place of `onnxruntime` and use `--device cuda`.

To export from either checkpoint format with PyTorch 2.6 or later, run:

```bash
python -m ben3.onnx ben3.safetensors ben3.onnx --image-size 1024
```

## Batched Image Inference

```python
images = [Image.open("a.jpg"), Image.open("b.jpg")]
foregrounds, masks = model.inference(images)
```

## Video Inference

### Transparent VP9 WebM

```python
model.segment_video(
    "input.mp4",
    output_path="foreground.webm",
    batch=8,
    webm=True,
    add_audio=True,
)
```

### Solid-background MP4

```python
model.segment_video(
    "input.mp4",
    output_path="foreground.mp4",
    batch=8,
    rgb_value=(255, 255, 255),
)
```

`ffmpeg` and `ffprobe` must be installed for transparent WebM output and audio muxing.

## Research Benchmarks — MHFNet

Our multi-hypothesis fusion architecture, MHFNet, achieves leading performance on the DIS5K benchmark for dichotomous image segmentation.

On the 2,000-image DIS-TE benchmark, our multi-hypothesis fusion framework improves weighted F-measure from 0.8915 to 0.9054 and reduces mean absolute error from 0.0277 to 0.0255 compared to single-hypothesis selection from the same retrained generator.

**These results correspond to the MHFNet research framework, not the standalone BEN3 generator released in this repository.**

### DIS-TE1–4 (2,000 Test Images)

| Method | Weighted F ↑ | Max F ↑ | MAE ↓ | S-measure ↑ | Mean E-measure ↑ |
|:-------|:------------:|:-------:|:-----:|:-----------:|:----------------:|
| IS-Net | 0.725 | 0.799 | 0.070 | 0.819 | 0.858 |
| InSPyReNet | 0.838 | 0.891 | 0.039 | 0.900 | 0.922 |
| BiRefNet | 0.858 | 0.900 | 0.035 | 0.901 | 0.934 |
| GenPercept | 0.856 | 0.875 | 0.036 | 0.885 | 0.939 |
| MVANet | 0.861 | 0.908 | 0.035 | 0.904 | 0.938 |
| DiffDIS | 0.892 | 0.911 | 0.027 | 0.905 | 0.951 |
| PDFNet-L | 0.876 | 0.915 | 0.030 | 0.916 | 0.944 |
| S3OD (Original) | 0.890 | 0.919 | 0.029 | 0.912 | 0.949 |
| S3OD (Retrained) | 0.892 | 0.920 | 0.028 | 0.919 | 0.948 |
| **MHFNet (Ours)** | **0.905** | **0.922** | **0.026** | **0.923** | **0.952** |

See the [MHFNet paper](https://arxiv.org/abs/2611.38399) for the complete evaluation.

## Architecture & Model Details

BEN3 is built on our research into multi-hypothesis segmentation, introduced in [MHFNet: Multi-Hypothesis Fusion Network for Dichotomous Image Segmentation](https://arxiv.org/abs/2611.38399) by Maxwell Meyer and Jack Spruyt — Prama LLC.

Unlike conventional segmentation models that produce a single foreground mask, BEN3 generates multiple candidate masks using a DINOv3 ViT-B/16 encoder and a DPT-style decoder. An auxiliary quality prediction head evaluates the candidate masks and selects the most promising prediction.

The full BEN3 pipeline introduces a second-stage fusion network that jointly processes the input image and multiple segmentation hypotheses to refine foreground boundaries and recover fine structures.

### Open Model Specifications

- **Task:** foreground/background segmentation and alpha-mask generation
- **Input:** RGB image(s)
- **Output:** foreground RGBA image(s) and 8-bit alpha mask(s)
- **Default inference size:** 1024×1024
- **Encoder:** DINOv3 ViT-B/16 architecture
- **Decoder:** DPT-style multi-scale feature fusion
- **Candidate masks:** 3
- **Mask selection:** learned auxiliary score head
- **Image inference:** single or batched
- **Video inference:** batched frame inference with transparent WebM or composited MP4 output

Both `ben3.safetensors` and `ben3.pth` include the full DINOv3 encoder state. The included code instantiates the encoder architecture from configuration and does not separately download Meta's backbone weights.

## Training Data

BEN3 was trained on our proprietary dataset of approximately 38,000 images for high-quality foreground segmentation and background removal.

The training dataset is proprietary to Prama LLC and is not included in this release.

## Intended Use

BEN3 is designed for high-quality image and video background removal, foreground extraction, compositing, e-commerce imagery, creative applications, and related computer vision workflows.

## Acknowledgements

BEN3 builds upon the multi-hypothesis segmentation architecture introduced in [S3OD: Towards Generalizable Salient Object Detection with Synthetic Data](https://arxiv.org/abs/2510.21605).

We thank Orest Kupyn, Hirokatsu Kataoka, and Christian Rupprecht for their contributions to salient object detection and for making their research and implementation publicly available.

We also acknowledge the Meta AI research team for their work on [DINOv3](https://github.com/facebookresearch/dinov3), which serves as the visual encoder architecture for BEN3.

## Citation

If you find BEN3 or our multi-hypothesis fusion framework useful in your research or applications, please consider citing our work:

```bibtex
@misc{meyer2026mhfnetmultihypothesisfusionnetwork,
    title={MHFNet: Multi-Hypothesis Fusion Network for Dichotomous Image Segmentation},
    author={Maxwell Meyer and Jack Spruyt},
    year={2026},
    eprint={2611.38399},
    archivePrefix={arXiv},
    primaryClass={cs.CV},
    url={https://arxiv.org/abs/2611.38399}
}
```

## License

The BEN3 implementation and publicly released hypothesis generator are released under the MIT License, subject to applicable third-party licensing terms.

## Contact

- **Website:** [backgrounderase.com](https://backgrounderase.com/)
- **Enterprise & Licensing:** [sales@backgrounderase.com](mailto:sales@backgrounderase.com)
- **GitHub:** [PramaLLC/BEN3](https://github.com/PramaLLC/BEN3/)
- **X:** [@PramaResearch](https://x.com/PramaResearch/)

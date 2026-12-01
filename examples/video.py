from ben3 import BEN3

model = BEN3("ben3.pth", device="cuda")
model.segment_video(
    "input.mp4",
    output_path="foreground.mp4",
    batch=8,
    webm=False,
    add_audio=True,
)

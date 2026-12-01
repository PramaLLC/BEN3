from PIL import Image
from ben3 import BEN3

model = BEN3("ben3.pth", device="cuda")
foreground, mask = model.inference(Image.open("input.jpg"))
foreground.save("foreground.png")
mask.save("mask.png")

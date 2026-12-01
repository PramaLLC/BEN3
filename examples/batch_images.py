from PIL import Image
from ben3 import BEN3

model = BEN3("ben3.pth", device="cuda")
images = [Image.open("input1.jpg"), Image.open("input2.jpg")]
foregrounds, masks = model.inference(images)
for i, (foreground, mask) in enumerate(zip(foregrounds, masks)):
    foreground.save(f"foreground_{i}.png")
    mask.save(f"mask_{i}.png")

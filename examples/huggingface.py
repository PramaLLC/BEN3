from PIL import Image
from ben3 import BEN3

model = BEN3.from_pretrained("YOUR_HF_ORG/BEN3", device="cuda")
foreground, mask = model.inference(Image.open("input.jpg"))
foreground.save("foreground.png")

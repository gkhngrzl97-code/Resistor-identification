import sys
from PIL import Image, ImageOps

src = sys.argv[1]
dst = sys.argv[2]

img = Image.open(src)
img = ImageOps.exif_transpose(img)   # утасны эргэлтийг засна
img = img.convert("RGB")
img.save(dst, "JPEG", quality=95)
print("Хадгалсан:", dst, img.size)
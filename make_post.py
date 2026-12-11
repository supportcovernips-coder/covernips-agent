"""Usage: python make_post.py [product_photo] [headline]   (needs: pip install pillow)"""
import sys, textwrap
from PIL import Image, ImageDraw, ImageFont, ImageOps

W, H = 1080, 1350
BG, INK, ACCENT = "#F8E9E4", "#3A2A28", "#B5655A"

def font(size):
    try:
        return ImageFont.truetype("DejaVuSans-Bold.ttf", size)
    except OSError:
        return ImageFont.load_default(size)

def make_post(photo=None, headline="Invisible under thin tops and white dresses", out="post.png"):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    def center(text, y, size, color):
        d.text((W / 2, y), text, font=font(size), fill=color, anchor="mm")
    center("COVER NIPS", 80, 40, ACCENT)
    for i, line in enumerate(textwrap.wrap(headline, 24)[:2]):
        center(line, 180 + i * 70, 54, INK)
    if photo:
        img.paste(ImageOps.pad(Image.open(photo).convert("RGB"), (900, 800), color="white"), (90, 330))
    else:
        d.rectangle((90, 330, 990, 1130), fill="white")
        center("Your product photo", 730, 40, ACCENT)
    center("Free shipping  •  30-day returns", 1195, 36, INK)
    d.rounded_rectangle((290, 1235, 790, 1315), 40, fill=ACCENT)
    center("Shop covernips.com", 1275, 34, "white")
    img.save(out)

if __name__ == "__main__":
    make_post(*sys.argv[1:3])

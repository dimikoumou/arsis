"""App icon: dark rounded tile, a ring in the cue colours (intro purple, build orange, drop red,
outro blue) and a waveform. Writes an .iconset folder for iconutil."""
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFilter

S = 1024


def draw():
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    # tile with a subtle vertical gradient
    tile = Image.new("RGBA", (S, S))
    td = ImageDraw.Draw(tile)
    for y in range(S):
        c = int(30 - 18 * y / S)
        td.line([(0, y), (S, y)], fill=(c, c + 1, c + 4, 255))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([100, 100, S - 100, S - 100], radius=185, fill=255)
    im.paste(tile, (0, 0), mask)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([100, 100, S - 100, S - 100], radius=185, outline=(60, 62, 70, 255), width=4)
    cx, cy, r = S // 2, S // 2, 270
    segs = [((170, 114, 255), 0.18), ((224, 100, 27), 0.16), ((230, 40, 40), 0.36), ((47, 143, 255), 0.30)]
    # glow
    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    a = -90.0
    for col, f in segs:
        gd.arc([cx - r, cy - r, cx + r, cy + r], a + 2, a + f * 360 - 2, fill=col + (150,), width=70)
        a += f * 360
    im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(28)))
    a = -90.0
    for col, f in segs:
        d.arc([cx - r, cy - r, cx + r, cy + r], a + 2.5, a + f * 360 - 2.5, fill=col + (255,), width=46)
        a += f * 360
    # waveform inside
    n = 21
    for i in range(n):
        x = cx - 170 + i * 340 / (n - 1)
        h = 30 + 150 * abs(math.sin(i * 0.9) * math.cos(i * 0.37)) * (0.35 + 0.65 * math.sin(math.pi * i / (n - 1)))
        d.rounded_rectangle([x - 6, cy - h / 2, x + 6, cy + h / 2], radius=6, fill=(232, 234, 238, 255))
    return im


def main(out):
    os.makedirs(out, exist_ok=True)
    im = draw()
    for s in (16, 32, 128, 256, 512):
        im.resize((s, s), Image.LANCZOS).save(os.path.join(out, f"icon_{s}x{s}.png"))
        im.resize((2 * s, 2 * s), Image.LANCZOS).save(os.path.join(out, f"icon_{s}x{s}@2x.png"))


if __name__ == "__main__":
    main(sys.argv[1])

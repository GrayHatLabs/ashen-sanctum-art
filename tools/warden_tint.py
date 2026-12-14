"""The Storm Warden's PixelLab sprite came out with a teal cloak; her portrait is moss green. Shift teal/cyan
pixels (hue 160-220 deg) toward moss green, keeping value. Used by pack.py for warden_hero frames, and by review."""
import colorsys
from PIL import Image


def moss(im: Image.Image) -> Image.Image:
    im = im.convert("RGBA").copy()
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
            if 0.44 <= h <= 0.61 and s > 0.18:
                # teal -> olive moss (~75 deg), a bit less saturated
                h2, s2, v2 = 0.21, s * 0.72, v * 0.95
                r2, g2, b2 = colorsys.hsv_to_rgb(h2, s2, v2)
                px[x, y] = (int(r2 * 255), int(g2 * 255), int(b2 * 255), a)
    return im

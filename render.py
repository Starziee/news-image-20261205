#!/usr/bin/env python3
"""Build-time renderer for the NI1205 front page.

Renders 'THE WORLD IN ONE DAY' — 30 stories from Saturday 5 December 2026 —
as a 1024x1024 newsprint front page. Runs with Pillow at build time; the
shipped main.py is stdlib-only and just copies the PNG to /output/entry.png.
All text, scenes and layout are drawn fresh for this competition.
"""
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W = H = 1024
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "entry.png")

# ---- palette: warm newsprint, one shared upper-left light ----
PAPER = (247, 242, 231)
PAPER_DK = (238, 231, 214)
INK = (26, 24, 20)
MUTED = (110, 100, 88)
RED = (179, 32, 44)
RED_DK = (138, 22, 33)
GOLD = (176, 141, 44)
GOLD_LT = (205, 168, 60)
BLUE = (31, 78, 121)
GREEN = (46, 125, 50)
AMBER = (176, 120, 20)
CARD = (255, 253, 247)
BORDER = (214, 205, 184)
SHADOW = (58, 44, 28)

# ---- fonts ----
_FONTS = {
    "serif_blk": "/usr/share/fonts/truetype/noto/NotoSerif-Black.ttf",
    "serif_b": "/usr/share/fonts/truetype/noto/NotoSerif-Bold.ttf",
    "serif": "/usr/share/fonts/truetype/noto/NotoSerif-Regular.ttf",
    "serif_i": "/usr/share/fonts/truetype/noto/NotoSerif-Italic.ttf",
    "sans_b": "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "sans": "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
}
_cache = {}


def F(name, size):
    key = (name, size)
    if key not in _cache:
        _cache[key] = ImageFont.truetype(_FONTS[name], size)
    return _cache[key]


def tw(d, text, font):
    return d.textlength(text, font=font)


def wrap(d, text, font, max_w):
    """Greedy word wrap, returns list of lines."""
    lines, cur = [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if tw(d, trial, font) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def vgrad(img, box, c_top, c_bot):
    """Vertical gradient inside box (x0,y0,x1,y1) on RGB image."""
    x0, y0, x1, y1 = box
    h = max(1, y1 - y0)
    d = ImageDraw.Draw(img)
    for y in range(y0, y1):
        t = (y - y0) / h
        c = tuple(int(c_top[i] + (c_bot[i] - c_top[i]) * t) for i in range(3))
        d.line([(x0, y), (x1, y)], fill=c)


def raised(img, box, fill=CARD, r=4, sh=3, border=BORDER):
    """2.5D raised card: soft drop shadow bottom-right, face, lit top-left edge.
    Takes the image (draws the shadow via an overlay, then the face)."""
    x0, y0, x1, y1 = box
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    od.rounded_rectangle([x0 + sh, y0 + sh, x1 + sh, y1 + sh], radius=r,
                         fill=(58, 44, 28, 70))
    ov = ov.filter(ImageFilter.GaussianBlur(2))
    img.paste(Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB"),
              (0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([x0, y0, x1, y1], radius=r, fill=fill, outline=border,
                        width=1)
    # lit top + left edge
    d.line([(x0 + r, y0), (x1 - r, y0)], fill=(255, 255, 255), width=1)
    d.line([(x0, y0 + r), (x0, y1 - r)], fill=(255, 255, 255), width=1)


def bevel_text(d, xy, text, font, face=INK, edge=(120, 96, 66), dx=2, dy=2):
    """Extruded text: dark offset layer, then face."""
    x, y = xy
    d.text((x + dx, y + dy), text, font=font, fill=edge)
    d.text((x, y), text, font=font, fill=face)


def chip(d, x, y, text, color):
    """Trust chip: small rounded rect with white bold caps text."""
    f = F("sans_b", 8)
    w = int(tw(d, text, f)) + 10
    h = 13
    d.rounded_rectangle([x, y, x + w, y + h], radius=6, fill=color)
    d.text((x + 5, y + 2), text, font=f, fill=(255, 255, 255))
    return w


CHIP_COLORS = {"CONFIRMED": GREEN, "OFFICIAL": BLUE, "REPORTED": AMBER,
               "CLAIM": RED}


def rrect_glow(img, box, color, blur=6):
    """Soft glow blob: draw filled ellipse on overlay, blur, composite."""
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    od.ellipse(box, fill=color + (150,))
    ov = ov.filter(ImageFilter.GaussianBlur(blur))
    img.paste(Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB"),
              (0, 0))


# ================= scene painters =================
# Each painter receives an RGB tile (w x h) and draws a rich, layered scene.
# All randomness is seeded, so the render is deterministic.

def _stars(d, w, h, n, seed, ymax=None):
    rng = random.Random(seed)
    ymax = ymax or h
    for _ in range(n):
        x = rng.randint(2, w - 3)
        y = rng.randint(2, ymax - 3)
        r = rng.choice([1, 1, 1, 2])
        d.ellipse([x - r, y - r, x + r, y + r], fill=(235, 235, 245))


def _smoke(d, x, y, r, base=(70, 66, 62), seed=1):
    rng = random.Random(seed)
    for i in range(9):
        dx = rng.randint(-r, r)
        dy = rng.randint(-r, r // 2)
        rr = rng.randint(r // 3, r // 2 + 2)
        shade = tuple(max(0, c - rng.randint(0, 25)) for c in base)
        d.ellipse([x + dx - rr, y + dy - rr, x + dx + rr, y + dy + rr],
                  fill=shade)


def _burst(d, x, y, r):
    """Explosion flash: white core, yellow, orange, red spikes."""
    for rr, col in [(r, (198, 52, 32)), (int(r * 0.72), (232, 118, 32)),
                    (int(r * 0.45), (245, 190, 60)), (int(r * 0.22), (255, 244, 200))]:
        d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=col)
    for ang in range(0, 360, 30):
        a = math.radians(ang)
        x2, y2 = x + int(math.cos(a) * r * 1.5), y + int(math.sin(a) * r * 1.5)
        d.line([(x, y), (x2, y2)], fill=(245, 190, 60), width=2)


def _skyline(d, w, base_y, color, seed, hmin, hmax, lit=True):
    rng = random.Random(seed)
    x = 0
    while x < w:
        bw = rng.randint(14, 30)
        bh = rng.randint(hmin, hmax)
        d.rectangle([x, base_y - bh, x + bw, base_y], fill=color)
        if lit:
            for _ in range(rng.randint(1, 4)):
                wx = rng.randint(x + 3, max(x + 4, x + bw - 5))
                wy = rng.randint(base_y - bh + 4, base_y - 6)
                d.rectangle([wx, wy, wx + 2, wy + 3],
                            fill=(250, 210, 110))
        x += bw + rng.randint(1, 5)


def _crowd(d, y, w, seed, colors):
    rng = random.Random(seed)
    x = 4
    while x < w - 4:
        c = rng.choice(colors)
        r = rng.randint(3, 5)
        d.ellipse([x - r, y - r, x + r, y + r], fill=c)          # head
        d.rectangle([x - r, y + r, x + r, y + r + 7], fill=c)    # body
        x += rng.randint(9, 14)


def _rain(d, w, h, seed, n=40):
    rng = random.Random(seed)
    for _ in range(n):
        x = rng.randint(0, w)
        y = rng.randint(0, h)
        ln = rng.randint(8, 16)
        d.line([(x, y), (x - 3, y + ln)], fill=(200, 210, 225), width=1)


def scene_ukraine(tile, w, h):
    d = ImageDraw.Draw(tile)
    vgrad(tile, (0, 0, w, h), (16, 22, 44), (64, 48, 60))
    _stars(d, w, h, 40, 11, ymax=h // 2)
    # orange glow on the horizon
    rrect_glow(tile, (w * 0.55, h * 0.55, w * 1.05, h * 1.0), (232, 120, 40), 10)
    d = ImageDraw.Draw(tile)
    # Kyiv skyline with a domed bell tower
    _skyline(d, w, h - 14, (12, 14, 30), 21, 22, 52)
    d.rectangle([w * 0.42, h - 14 - 58, w * 0.47, h - 14], fill=(12, 14, 30))
    d.ellipse([w * 0.415, h - 14 - 70, w * 0.475, h - 14 - 52],
              fill=(12, 14, 30))
    # dam silhouette across the bottom
    d.rectangle([0, h - 14, w, h - 6], fill=(8, 10, 22))
    d.rectangle([0, h - 6, w, h], fill=(30, 42, 66))
    for x in range(6, w, 26):
        d.line([(x, h - 5), (x + 14, h - 5)], fill=(120, 150, 200), width=1)
    # explosions + smoke over the city
    _burst(d, int(w * 0.72), int(h * 0.42), 13)
    _burst(d, int(w * 0.28), int(h * 0.55), 9)
    _smoke(d, int(w * 0.72), int(h * 0.30), 16, seed=3)
    _smoke(d, int(w * 0.28), int(h * 0.42), 12, seed=4)
    # missile trails arcing down
    d.arc([w * 0.05, -h * 0.5, w * 0.75, h * 0.9], 300, 350,
          fill=(255, 240, 200), width=2)
    d.arc([w * 0.35, -h * 0.6, w * 1.05, h * 0.8], 300, 345,
          fill=(255, 240, 200), width=2)


def scene_rekodiq(tile, w, h):
    d = ImageDraw.Draw(tile)
    vgrad(tile, (0, 0, w, h), (92, 62, 78), (214, 138, 74))
    d.ellipse([int(w * 0.78), int(h * 0.10), int(w * 0.92), int(h * 0.32)],
              fill=(255, 214, 150))
    # distant mountains
    d.polygon([(0, h * 0.62), (w * 0.18, h * 0.38), (w * 0.36, h * 0.62),
               (w * 0.55, h * 0.44), (w * 0.75, h * 0.62), (w, h * 0.48),
               (w, h * 0.62)], fill=(110, 70, 66))
    # desert floor
    d.rectangle([0, int(h * 0.62), w, h], fill=(196, 148, 92))
    d.rectangle([0, int(h * 0.62), w, int(h * 0.66)], fill=(170, 122, 74))
    # mine headframe + camp
    hx = int(w * 0.30)
    d.polygon([(hx - 16, h * 0.66), (hx + 16, h * 0.66), (hx + 6, h * 0.28),
               (hx - 6, h * 0.28)], fill=(52, 42, 38))
    d.rectangle([hx - 10, int(h * 0.26), hx + 10, int(h * 0.32)],
                fill=(40, 32, 30))
    d.line([(hx, int(h * 0.28)), (hx + 26, int(h * 0.62))], fill=(40, 32, 30),
           width=3)
    for bx, bw_, bh_ in [(0.52, 0.16, 0.20), (0.70, 0.13, 0.15),
                         (0.86, 0.12, 0.18)]:
        bx = int(w * bx)
        d.rectangle([bx, int(h * 0.66 - h * bh_), bx + int(w * bw_),
                     int(h * 0.66)], fill=(74, 58, 48))
        for wx in range(bx + 4, bx + int(w * bw_) - 4, 8):
            d.rectangle([wx, int(h * 0.66 - h * bh_) + 4, wx + 3,
                         int(h * 0.66 - h * bh_) + 8], fill=(250, 210, 110))
    # floodlight beams
    for fx in (int(w * 0.55), int(w * 0.88)):
        d.polygon([(fx, int(h * 0.50)), (fx - 26, int(h * 0.10)),
                   (fx - 12, int(h * 0.10))], fill=(255, 240, 190))
        d.ellipse([fx - 3, int(h * 0.48), fx + 3, int(h * 0.54)],
                  fill=(255, 250, 220))
    # helicopter silhouette + dust
    hx2, hy2 = int(w * 0.62), int(h * 0.22)
    d.ellipse([hx2 - 10, hy2 - 4, hx2 + 10, hy2 + 4], fill=(30, 26, 24))
    d.line([(hx2 + 10, hy2), (hx2 + 26, hy2)], fill=(30, 26, 24), width=2)
    d.line([(hx2 - 14, hy2 - 2), (hx2 + 14, hy2 - 2)], fill=(30, 26, 24),
           width=2)
    _smoke(d, int(w * 0.18), int(h * 0.80), 18, base=(150, 118, 84), seed=7)


def scene_forthood(tile, w, h):
    d = ImageDraw.Draw(tile)
    vgrad(tile, (0, 0, w, h), (214, 178, 128), (128, 150, 178))
    d.ellipse([int(w * 0.72), int(h * 0.10), int(w * 0.84), int(h * 0.28)],
              fill=(255, 226, 160))
    # barracks silhouette
    _skyline(d, w, h - 18, (52, 58, 66), 31, 12, 26, lit=False)
    # parade ground
    d.rectangle([0, h - 18, w, h], fill=(96, 88, 70))
    d.rectangle([0, h - 18, w, h - 14], fill=(120, 110, 88))
    # flagpole + US flag at half-staff
    fx = int(w * 0.14)
    d.line([(fx, int(h * 0.12)), (fx, h - 18)], fill=(40, 40, 40), width=3)
    d.ellipse([fx - 3, int(h * 0.10), fx + 3, int(h * 0.15)],
              fill=(212, 175, 55))
    fw, fh = int(w * 0.20), int(h * 0.20)
    fy = int(h * 0.30)
    for i in range(7):
        col = (178, 34, 52) if i % 2 == 0 else (240, 240, 235)
        d.rectangle([fx + 2, fy + i * fh // 7, fx + 2 + fw,
                     fy + (i + 1) * fh // 7], fill=col)
    d.rectangle([fx + 2, fy, fx + 2 + fw // 2, fy + fh * 4 // 7],
                fill=(40, 60, 110))
    # firing squad: six figures in a line with rifles, foreground scale
    for i in range(6):
        sx = int(w * 0.44) + i * int(w * 0.062)
        sy = h - 18
        d.ellipse([sx - 5, sy - 36, sx + 5, sy - 26], fill=(28, 30, 34))
        d.rectangle([sx - 5, sy - 26, sx + 5, sy], fill=(28, 30, 34))
        d.line([(sx + 3, sy - 28), (sx + 20, sy - 38)], fill=(28, 30, 34),
               width=3)
        d.line([(sx - 4, sy), (sx - 4, sy - 2)], fill=(28, 30, 34), width=3)
    # low sun glow on the ground
    rrect_glow(tile, (w * 0.55, h * 0.55, w * 1.0, h * 0.95), (255, 200, 120),
               12)


def scene_gambia(tile, w, h):
    d = ImageDraw.Draw(tile)
    vgrad(tile, (0, 0, w, h), (126, 186, 228), (238, 222, 170))
    d.ellipse([int(w * 0.80), int(h * 0.06), int(w * 0.94), int(h * 0.26)],
              fill=(255, 240, 180))
    # baobab tree
    tx = int(w * 0.12)
    d.polygon([(tx - 8, h * 0.72), (tx + 8, h * 0.72), (tx + 5, h * 0.40),
               (tx - 5, h * 0.40)], fill=(96, 70, 44))
    for ang in (-40, -15, 10, 35):
        a = math.radians(ang - 90)
        d.line([(tx, int(h * 0.42)), (tx + int(math.cos(a) * 26),
                int(h * 0.42) + int(math.sin(a) * 22))], fill=(96, 70, 44),
               width=4)
    d.ellipse([tx - 30, int(h * 0.28), tx + 30, int(h * 0.44)],
              fill=(86, 128, 66))
    # polling station
    px = int(w * 0.42)
    d.rectangle([px, int(h * 0.44), px + int(w * 0.30), int(h * 0.78)],
                fill=(232, 222, 196))
    d.polygon([(px - 8, int(h * 0.44)), (px + int(w * 0.15), int(h * 0.30)),
               (px + int(w * 0.30) + 8, int(h * 0.44))], fill=(178, 34, 52))
    d.rectangle([px + int(w * 0.12), int(h * 0.60), px + int(w * 0.18),
                 int(h * 0.78)], fill=(90, 70, 50))
    # ballot drum with a marble dropping in
    dx0 = int(w * 0.80)
    d.ellipse([dx0 - 12, int(h * 0.62), dx0 + 12, int(h * 0.70)],
              fill=(40, 90, 60))
    d.rectangle([dx0 - 12, int(h * 0.66), dx0 + 12, int(h * 0.80)],
                fill=(40, 90, 60))
    d.ellipse([dx0 - 12, int(h * 0.76), dx0 + 12, int(h * 0.82)],
              fill=(28, 64, 44))
    d.rectangle([dx0 - 5, int(h * 0.60), dx0 + 5, int(h * 0.63)],
                fill=(20, 20, 20))
    d.ellipse([dx0 - 3, int(h * 0.50), dx0 + 3, int(h * 0.56)],
              fill=(220, 220, 230))
    # voters queue
    _crowd(d, int(h * 0.86), w, 41,
           [(178, 34, 52), (30, 90, 60), (210, 160, 40), (40, 60, 110),
            (120, 60, 90)])
    d.rectangle([0, int(h * 0.90), w, h], fill=(188, 158, 110))


def scene_gaza(tile, w, h):
    d = ImageDraw.Draw(tile)
    vgrad(tile, (0, 0, w, h), (74, 82, 96), (140, 148, 160))
    # heavy cloud bank
    for cx, cy, cr in [(0.2, 0.16, 30), (0.45, 0.10, 38), (0.7, 0.18, 32),
                       (0.9, 0.12, 26)]:
        d.ellipse([int(w * cx) - cr, int(h * cy) - cr // 2,
                   int(w * cx) + cr, int(h * cy) + cr // 2],
                  fill=(52, 58, 70))
    _rain(d, w, h, 51, n=46)
    # flooded ground
    d.rectangle([0, int(h * 0.62), w, h], fill=(96, 112, 128))
    for x in range(8, w, 34):
        d.line([(x, int(h * 0.86)), (x + 20, int(h * 0.86))],
               fill=(170, 190, 210), width=1)
        d.line([(x + 6, int(h * 0.74)), (x + 16, int(h * 0.74))],
               fill=(150, 170, 195), width=1)
    # tents, some half-submerged and tilted
    for i, (tx, tw_, tilt) in enumerate([(0.06, 0.20, -6), (0.30, 0.24, 5),
                                        (0.58, 0.20, -4), (0.80, 0.18, 7)]):
        tx = int(w * tx)
        tw_ = int(w * tw_)
        top = int(h * (0.44 + (i % 2) * 0.06))
        d.polygon([(tx, int(h * 0.68)), (tx + tw_ // 2, top + tilt),
                   (tx + tw_, int(h * 0.68))], fill=(216, 206, 182))
        d.line([(tx + tw_ // 2, top + tilt), (tx + tw_ // 2, int(h * 0.68))],
               fill=(150, 140, 120), width=1)
        d.polygon([(tx, int(h * 0.68)), (tx + tw_ // 2, top + tilt),
                   (tx + tw_, int(h * 0.68))], outline=(120, 110, 90))
    # two figures wading
    for fx in (int(w * 0.42), int(w * 0.66)):
        d.ellipse([fx - 4, int(h * 0.58), fx + 4, int(h * 0.66)],
                  fill=(40, 40, 48))
        d.rectangle([fx - 4, int(h * 0.66), fx + 4, int(h * 0.80)],
                    fill=(90, 70, 90))


def scene_houthi(tile, w, h):
    d = ImageDraw.Draw(tile)
    vgrad(tile, (0, 0, w, h), (10, 16, 38), (48, 52, 78))
    _stars(d, w, h, 36, 61, ymax=h // 2)
    # interceptor trail arcing up, bright head
    d.arc([w * 0.10, -h * 0.30, w * 0.90, h * 1.05], 295, 335,
          fill=(255, 220, 140), width=3)
    d.ellipse([int(w * 0.68) - 5, int(h * 0.16) - 5, int(w * 0.68) + 5,
               int(h * 0.16) + 5], fill=(255, 244, 200))
    rrect_glow(tile, (w * 0.58, h * 0.04, w * 0.80, h * 0.30),
               (255, 200, 90), 8)
    d = ImageDraw.Draw(tile)
    # Riyadh skyline with the Kingdom Centre tower (arched top)
    _skyline(d, w, h - 12, (14, 16, 32), 71, 18, 44)
    kx = int(w * 0.62)
    d.rectangle([kx, int(h * 0.30), kx + 18, h - 12], fill=(14, 16, 32))
    d.polygon([(kx, int(h * 0.30)), (kx + 9, int(h * 0.18)),
               (kx + 18, int(h * 0.30))], fill=(14, 16, 32))
    d.ellipse([kx + 5, int(h * 0.24), kx + 13, int(h * 0.32)],
              fill=(255, 220, 140))
    # city lights along the base
    for x in range(6, w, 18):
        d.rectangle([x, h - 12, x + 3, h - 9], fill=(250, 210, 110))
    # second, fainter trail (the drone)
    d.arc([w * 0.30, -h * 0.10, w * 1.10, h * 1.0], 300, 330,
          fill=(180, 190, 220), width=1)


def scene_tankers(tile, w, h):
    d = ImageDraw.Draw(tile)
    vgrad(tile, (0, 0, w, h), (96, 84, 96), (196, 120, 72))
    d.ellipse([int(w * 0.74), int(h * 0.08), int(w * 0.88), int(h * 0.28)],
              fill=(255, 214, 150))
    # sea
    d.rectangle([0, int(h * 0.58), w, h], fill=(52, 66, 88))
    for x in range(0, w, 30):
        d.line([(x, int(h * 0.66)), (x + 18, int(h * 0.66))],
               fill=(90, 110, 140), width=1)
        d.line([(x + 10, int(h * 0.82)), (x + 26, int(h * 0.82))],
               fill=(80, 100, 130), width=1)
    # tanker 1 (left, burning)
    t1x = int(w * 0.10)
    d.rectangle([t1x, int(h * 0.46), t1x + int(w * 0.38), int(h * 0.60)],
                fill=(28, 28, 34))
    d.rectangle([t1x + int(w * 0.30), int(h * 0.36), t1x + int(w * 0.38),
                 int(h * 0.46)], fill=(40, 40, 46))
    d.rectangle([t1x, int(h * 0.56), t1x + int(w * 0.38), int(h * 0.60)],
                fill=(120, 40, 30))
    # tanker 2 (right, smoking)
    t2x = int(w * 0.58)
    d.rectangle([t2x, int(h * 0.50), t2x + int(w * 0.34), int(h * 0.62)],
                fill=(24, 26, 32))
    d.rectangle([t2x + int(w * 0.04), int(h * 0.42), t2x + int(w * 0.10),
                 int(h * 0.50)], fill=(36, 38, 44))
    # fireballs + black smoke
    _burst(d, int(w * 0.28), int(h * 0.40), 12)
    _burst(d, int(w * 0.72), int(h * 0.46), 8)
    _smoke(d, int(w * 0.28), int(h * 0.26), 15, base=(40, 38, 36), seed=8)
    _smoke(d, int(w * 0.72), int(h * 0.32), 12, base=(40, 38, 36), seed=9)
    # orange glow on the water under the fires
    for cx in (0.28, 0.72):
        d.ellipse([int(w * cx) - 26, int(h * 0.62), int(w * cx) + 26,
                   int(h * 0.72)], fill=(220, 120, 40))


def scene_doha(tile, w, h):
    d = ImageDraw.Draw(tile)
    vgrad(tile, (0, 0, w, h), (70, 90, 130), (232, 190, 130))
    d.ellipse([int(w * 0.10), int(h * 0.10), int(w * 0.24), int(h * 0.30)],
              fill=(255, 228, 170))
    # West Bay towers: twisted tower, torch, pyramid Sheraton
    # twisted tower
    tx = int(w * 0.30)
    for i in range(6):
        off = (i % 2) * 6 - 3
        d.rectangle([tx + off, int(h * (0.22 + i * 0.07)),
                     tx + 22 + off, int(h * (0.29 + i * 0.07))],
                    fill=(52, 62, 78))
    # torch tower
    rx = int(w * 0.52)
    d.polygon([(rx, int(h * 0.62)), (rx + 8, int(h * 0.14)),
               (rx + 16, int(h * 0.62))], fill=(64, 72, 88))
    d.ellipse([rx + 2, int(h * 0.10), rx + 14, int(h * 0.18)],
              fill=(255, 200, 90))
    # Sheraton pyramid
    px = int(w * 0.72)
    d.polygon([(px, int(h * 0.62)), (px + 26, int(h * 0.30)),
               (px + 52, int(h * 0.62))], fill=(74, 80, 92))
    d.line([(px + 26, int(h * 0.30)), (px + 26, int(h * 0.62))],
           fill=(120, 128, 140), width=1)
    # corniche water + reflections
    d.rectangle([0, int(h * 0.62), w, h], fill=(44, 68, 92))
    for x in range(4, w, 26):
        d.line([(x, int(h * 0.72)), (x + 14, int(h * 0.72))],
               fill=(150, 170, 200), width=1)
        d.line([(x + 8, int(h * 0.86)), (x + 18, int(h * 0.86))],
               fill=(130, 150, 185), width=1)
    # row of flags along the corniche
    for i in range(7):
        fx = 10 + i * int(w * 0.13)
        d.line([(fx, int(h * 0.56)), (fx, int(h * 0.64))],
               fill=(240, 240, 235), width=1)
        col = [(128, 0, 32), (255, 255, 255), (0, 90, 60), (200, 30, 40),
               (30, 60, 140), (240, 200, 60), (128, 0, 32)][i]
        d.polygon([(fx, int(h * 0.56)), (fx + 10, int(h * 0.58)),
                   (fx, int(h * 0.60))], fill=col)


def scene_venezuela(tile, w, h):
    d = ImageDraw.Draw(tile)
    vgrad(tile, (0, 0, w, h), (150, 190, 225), (240, 214, 170))
    # mountains
    d.polygon([(0, h * 0.55), (w * 0.25, h * 0.28), (w * 0.45, h * 0.55),
               (w * 0.65, h * 0.34), (w, h * 0.55), (w, h * 0.62),
               (0, h * 0.62)], fill=(96, 110, 96))
    # road
    d.polygon([(0, h * 0.78), (w, h * 0.66), (w, h), (0, h)],
              fill=(88, 82, 76))
    d.line([(0, int(h * 0.86)), (w, int(h * 0.76))], fill=(240, 230, 200),
           width=2)
    # convoy: two cars
    for cx, col in [(0.30, (40, 40, 46)), (0.55, (120, 30, 30))]:
        cx = int(w * cx)
        cy = int(h * 0.72)
        d.rounded_rectangle([cx - 20, cy - 8, cx + 20, cy + 6], radius=4,
                            fill=col)
        d.polygon([(cx - 12, cy - 8), (cx - 6, cy - 16), (cx + 10, cy - 16),
                   (cx + 14, cy - 8)], fill=col)
        d.ellipse([cx - 14, cy + 2, cx - 6, cy + 10], fill=(20, 20, 20))
        d.ellipse([cx + 6, cy + 2, cx + 14, cy + 10], fill=(20, 20, 20))
    # crowd on the roadside + stones in the air
    _crowd(d, int(h * 0.60), w, 81,
           [(30, 60, 110), (150, 40, 40), (60, 90, 50), (180, 140, 60)])
    rng = random.Random(91)
    for _ in range(8):
        x = rng.randint(int(w * 0.25), int(w * 0.75))
        y = rng.randint(int(h * 0.30), int(h * 0.55))
        d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(90, 86, 80))
        d.arc([x - 8, y - 4, x + 8, y + 10], 200, 340, fill=(200, 196, 188),
              width=1)
    _smoke(d, int(w * 0.70), int(h * 0.82), 14, base=(170, 158, 140), seed=12)


def scene_greece(tile, w, h):
    d = ImageDraw.Draw(tile)
    vgrad(tile, (0, 0, w, h), (18, 28, 52), (38, 52, 84))
    # server racks
    for i in range(4):
        rx = 8 + i * int(w * 0.24)
        rw = int(w * 0.20)
        d.rectangle([rx, int(h * 0.16), rx + rw, int(h * 0.86)],
                    fill=(16, 20, 32))
        d.rectangle([rx, int(h * 0.16), rx + rw, int(h * 0.86)],
                    outline=(70, 84, 110))
        rng = random.Random(100 + i)
        for row in range(6):
            y = int(h * 0.22) + row * int(h * 0.10)
            d.rectangle([rx + 4, y, rx + rw - 4, y + 6], fill=(28, 34, 50))
            for lx in range(rx + 7, rx + rw - 8, 9):
                col = rng.choice([(60, 220, 120), (250, 190, 60),
                                  (220, 60, 60), (90, 160, 255)])
                d.ellipse([lx, y + 2, lx + 2, y + 4], fill=col)
    # big padlock in the middle
    cx, cy = int(w * 0.50), int(h * 0.48)
    d.arc([cx - 14, cy - 26, cx + 14, cy + 2], 180, 360,
          fill=(240, 200, 80), width=5)
    d.rounded_rectangle([cx - 20, cy - 6, cx + 20, cy + 20], radius=4,
                        fill=(240, 200, 80))
    d.ellipse([cx - 3, cy + 2, cx + 3, cy + 8], fill=(18, 28, 52))
    d.rectangle([cx - 1, cy + 7, cx + 1, cy + 13], fill=(18, 28, 52))
    # warning triangle
    tx, ty = int(w * 0.82), int(h * 0.24)
    d.polygon([(tx, ty - 12), (tx + 13, ty + 9), (tx - 13, ty + 9)],
              fill=(250, 190, 60))
    d.text((tx - 2, ty - 8), "!", font=F("sans_b", 13), fill=(18, 28, 52))


def scene_chelsea(tile, w, h):
    d = ImageDraw.Draw(tile)
    vgrad(tile, (0, 0, w, h), (12, 20, 44), (36, 48, 78))
    # stands: dot crowd texture
    rng = random.Random(111)
    for _ in range(220):
        x = rng.randint(2, w - 3)
        y = rng.randint(4, int(h * 0.30))
        d.ellipse([x - 1, y - 1, x + 1, y + 1],
                  fill=rng.choice([(220, 220, 225), (60, 120, 200),
                                   (200, 60, 60), (240, 200, 90)]))
    # floodlight towers
    for fx in (int(w * 0.10), int(w * 0.90)):
        d.line([(fx, int(h * 0.06)), (fx, int(h * 0.34))], fill=(200, 200, 210),
               width=3)
        d.rectangle([fx - 10, int(h * 0.02), fx + 10, int(h * 0.08)],
                    fill=(230, 230, 240))
        for lx in (-7, 0, 7):
            d.ellipse([fx + lx - 2, int(h * 0.04), fx + lx + 2, int(h * 0.06)],
                      fill=(255, 250, 200))
    # pitch
    d.rectangle([0, int(h * 0.34), w, h], fill=(34, 128, 60))
    for i in range(5):
        d.rectangle([0, int(h * (0.34 + i * 0.132)), w,
                     int(h * (0.34 + (i + 1) * 0.132))],
                    fill=(30, 118, 56) if i % 2 else (38, 138, 66))
    d.line([(0, int(h * 0.60)), (w, int(h * 0.60))], fill=(240, 240, 235),
           width=1)
    d.ellipse([int(w * 0.44), int(h * 0.52), int(w * 0.56), int(h * 0.68)],
              outline=(240, 240, 235), width=1)
    # players: blue vs red
    rng = random.Random(121)
    for i in range(5):
        x = rng.randint(12, w - 12)
        y = rng.randint(int(h * 0.44), int(h * 0.92))
        col = (20, 60, 180) if i % 2 == 0 else (200, 30, 30)
        d.ellipse([x - 4, y - 8, x + 4, y], fill=col)
        d.rectangle([x - 4, y, x + 4, y + 8], fill=col)
        d.rectangle([x - 3, y + 8, x - 1, y + 13], fill=(20, 20, 20))
        d.rectangle([x + 1, y + 8, x + 3, y + 13], fill=(20, 20, 20))
    # ball + motion
    bx, by = int(w * 0.68), int(h * 0.72)
    d.ellipse([bx - 4, by - 4, bx + 4, by + 4], fill=(255, 255, 255))
    d.line([(bx - 16, by - 2), (bx - 6, by - 2)], fill=(255, 255, 255),
           width=1)
    d.line([(bx - 22, by + 2), (bx - 10, by + 2)], fill=(255, 255, 255),
           width=1)


def scene_uganda(tile, w, h):
    d = ImageDraw.Draw(tile)
    vgrad(tile, (0, 0, w, h), (140, 190, 230), (240, 220, 170))
    # trees
    for tx in (int(w * 0.08), int(w * 0.92)):
        d.rectangle([tx - 3, int(h * 0.42), tx + 3, int(h * 0.66)],
                    fill=(96, 70, 44))
        d.ellipse([tx - 16, int(h * 0.22), tx + 16, int(h * 0.46)],
                  fill=(70, 120, 60))
    # road
    d.polygon([(0, h * 0.78), (w, h * 0.66), (w, h), (0, h)],
              fill=(90, 84, 78))
    d.line([(0, int(h * 0.88)), (w, int(h * 0.78))], fill=(240, 230, 200),
           width=2)
    # bus (left, swerved) — side view
    bx, by = int(w * 0.16), int(h * 0.60)
    d.rounded_rectangle([bx, by - 16, bx + 62, by + 8], radius=5,
                        fill=(200, 170, 40))
    d.rectangle([bx + 8, by - 26, bx + 54, by - 16], fill=(200, 170, 40))
    for wx in range(bx + 10, bx + 52, 12):
        d.rectangle([wx, by - 24, wx + 8, by - 18], fill=(180, 220, 240))
    d.ellipse([bx + 10, by + 4, bx + 20, by + 12], fill=(20, 20, 20))
    d.ellipse([bx + 42, by + 4, bx + 52, by + 12], fill=(20, 20, 20))
    # taxi (right, crumpled front)
    tx, ty = int(w * 0.58), int(h * 0.66)
    d.polygon([(tx, ty - 6), (tx + 34, ty - 6), (tx + 40, ty + 6),
               (tx, ty + 6)], fill=(230, 230, 225))
    d.polygon([(tx + 8, ty - 6), (tx + 14, ty - 14), (tx + 26, ty - 14),
               (tx + 30, ty - 6)], fill=(230, 230, 225))
    d.polygon([(tx + 34, ty - 6), (tx + 40, ty + 6), (tx + 30, ty + 6),
               (tx + 28, ty - 2)], fill=(160, 40, 30))
    d.ellipse([tx + 6, ty + 2, tx + 14, ty + 10], fill=(20, 20, 20))
    d.ellipse([tx + 26, ty + 2, tx + 34, ty + 10], fill=(20, 20, 20))
    # dust cloud + emergency light
    _smoke(d, int(w * 0.46), int(h * 0.62), 16, base=(190, 178, 158), seed=13)
    ex, ey = int(w * 0.86), int(h * 0.52)
    d.ellipse([ex - 5, ey - 5, ex + 5, ey + 5], fill=(220, 40, 40))
    rrect_glow(tile, (ex - 12, ey - 12, ex + 12, ey + 12), (220, 60, 60), 4)


def scene_f1(tile, w, h):
    d = ImageDraw.Draw(tile)
    vgrad(tile, (0, 0, w, h), (88, 70, 110), (240, 150, 80))
    d.ellipse([int(w * 0.76), int(h * 0.10), int(w * 0.92), int(h * 0.34)],
              fill=(255, 214, 140))
    # grandstand silhouette
    d.polygon([(0, int(h * 0.52)), (int(w * 0.34), int(h * 0.52)),
               (int(w * 0.30), int(h * 0.34)), (int(w * 0.04), int(h * 0.34))],
              fill=(52, 48, 56))
    for x in range(8, int(w * 0.32), 10):
        d.ellipse([x, int(h * 0.40), x + 3, int(h * 0.43)],
                  fill=(230, 220, 200))
    # track
    d.rectangle([0, int(h * 0.62), w, h], fill=(60, 60, 66))
    d.rectangle([0, int(h * 0.62), w, int(h * 0.66)], fill=(200, 200, 200))
    # checkered flag
    fx, fy = int(w * 0.86), int(h * 0.36)
    d.line([(fx, fy), (fx, int(h * 0.60))], fill=(30, 30, 30), width=2)
    for r in range(3):
        for c in range(4):
            col = (20, 20, 20) if (r + c) % 2 == 0 else (245, 245, 245)
            d.rectangle([fx + 2 + c * 7, fy + r * 7, fx + 9 + c * 7,
                         fy + 7 + r * 7], fill=col)
    # race car: low open-wheel profile, side view
    cx, cy = int(w * 0.42), int(h * 0.76)
    d.polygon([(cx - 52, cy - 2), (cx - 30, cy - 12), (cx + 8, cy - 14),
               (cx + 34, cy - 8), (cx + 48, cy - 2), (cx + 40, cy + 4),
               (cx - 48, cy + 4)], fill=(200, 30, 40))
    d.polygon([(cx - 6, cy - 14), (cx + 2, cy - 22), (cx + 10, cy - 14)],
              fill=(30, 30, 34))  # halo + cockpit
    d.rectangle([cx + 30, cy - 16, cx + 52, cy - 12], fill=(200, 30, 40))
    for wx, wr in [(cx - 40, 10), (cx + 34, 10)]:
        d.ellipse([wx - wr, cy - 4, wx + wr, cy + 14], fill=(18, 18, 20))
        d.ellipse([wx - 4, cy + 2, wx + 4, cy + 8], fill=(120, 120, 130))
    # speed lines
    for i, (sx, sy, ln) in enumerate([(0.06, 0.70, 26), (0.10, 0.80, 34),
                                      (0.02, 0.86, 22)]):
        d.line([(int(w * sx), int(h * sy)),
                (int(w * sx) + ln, int(h * sy))], fill=(255, 240, 200),
               width=2)


# ================= 3D globe =================
CONTINENTS = {
    "N America": [(-168, 66), (-140, 70), (-120, 72), (-95, 80), (-80, 73),
                  (-75, 62), (-70, 45), (-75, 35), (-80, 26), (-85, 30),
                  (-90, 21), (-97, 16), (-105, 20), (-115, 28), (-125, 40),
                  (-125, 49), (-140, 60), (-155, 58), (-165, 60)],
    "S America": [(-80, 10), (-77, 4), (-80, -3), (-81, -6), (-70, -18),
                  (-70, -30), (-70, -40), (-65, -55), (-65, -45),
                  (-58, -35), (-48, -28), (-40, -20), (-35, -8), (-45, -3),
                  (-50, 0), (-60, 5), (-70, 10)],
    "Africa": [(-17, 15), (-17, 21), (-10, 31), (-5, 35), (10, 37),
               (20, 32), (30, 31), (32, 31), (35, 28), (37, 22), (40, 15),
               (43, 11), (48, 11), (51, 12), (44, 0), (40, -10), (36, -18),
               (32, -26), (26, -34), (19, -35), (15, -27), (12, -18),
               (9, -1), (9, 4), (-8, 4), (-13, 8), (-17, 12)],
    "Eurasia": [(-10, 36), (-9, 43), (-2, 48), (-5, 50), (0, 51), (5, 53),
                (8, 57), (10, 59), (18, 56), (21, 55), (24, 58), (28, 60),
                (30, 62), (40, 68), (50, 69), (60, 69), (70, 72), (80, 73),
                (90, 75), (100, 77), (110, 76), (120, 73), (130, 72),
                (140, 72), (150, 70), (160, 69), (170, 66), (178, 65),
                (170, 60), (162, 56), (158, 52), (150, 60), (142, 55),
                (140, 50), (135, 43), (130, 42), (127, 40), (122, 38),
                (120, 32), (115, 23), (110, 20), (108, 18), (105, 10),
                (103, 8), (100, 7), (98, 10), (95, 16), (92, 21), (88, 22),
                (85, 19), (80, 15), (77, 8), (75, 12), (72, 20), (68, 23),
                (66, 25), (62, 25), (58, 26), (56, 27), (52, 28), (50, 29),
                (48, 30), (44, 29), (40, 28), (38, 31), (36, 36), (33, 36),
                (30, 36), (27, 37), (23, 36), (20, 40), (19, 42), (15, 44),
                (12, 44), (8, 44), (3, 43), (0, 40), (-2, 37), (-6, 36),
                (-9, 37)],
    "Australia": [(114, -22), (113, -26), (115, -33), (118, -35),
                  (124, -33), (130, -32), (135, -35), (138, -35),
                  (140, -38), (145, -38), (150, -37), (153, -32),
                  (153, -27), (150, -23), (146, -19), (142, -15),
                  (142, -11), (137, -12), (135, -15), (132, -12),
                  (130, -13), (126, -14), (122, -17), (118, -20)],
}


def _project(lon, lat, cx, cy, r, lon0=20.0, lat0=25.0):
    """Orthographic projection. Returns (x, y, cos_c); cos_c<0 = far side."""
    lo, la = math.radians(lon), math.radians(lat)
    lo0, la0 = math.radians(lon0), math.radians(lat0)
    cos_c = (math.sin(la0) * math.sin(la)
             + math.cos(la0) * math.cos(la) * math.cos(lo - lo0))
    x = cx + r * math.cos(la) * math.sin(lo - lo0)
    y = cy - r * (math.cos(la0) * math.sin(la)
                  - math.sin(la0) * math.cos(la) * math.cos(lo - lo0))
    return x, y, cos_c


def draw_globe(img, box, pins):
    """Shaded 3D sphere with continents, grid, terminator and numbered pins.
    pins: list of (number, lon, lat). Far-side pins clamp to the limb."""
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2 + 4
    r = min(x1 - x0, y1 - y0) // 2 - 4
    # sphere mask (for clipping light + terminator to the disc)
    smask = Image.new("L", img.size, 0)
    smd = ImageDraw.Draw(smask)
    smd.ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    # ocean disc
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    od.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(52, 96, 130, 255))
    img.paste(Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB"),
              (0, 0))
    # soft light from the upper-left, clipped to the disc
    glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([cx - r, cy - r, cx + r * 0.35, cy + r * 0.35],
               fill=(255, 255, 255, 70))
    glow = glow.filter(ImageFilter.GaussianBlur(10))
    glow.putalpha(Image.composite(glow.split()[3],
                                  Image.new("L", img.size, 0), smask))
    img.paste(Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB"),
              (0, 0))
    d = ImageDraw.Draw(img)
    # continents (only the visible half of each polygon edge chain)
    for pts in CONTINENTS.values():
        proj = [_project(lo, la, cx, cy, r) for lo, la in pts]
        vis = [(x, y) for x, y, c in proj if c > -0.05]
        if len(vis) >= 3:
            d.polygon(vis, fill=(198, 178, 132), outline=(150, 130, 90))
    # graticule: meridians + parallels
    for lon in range(-160, 181, 30):
        pts = []
        for lat in range(-80, 81, 4):
            x, y, c = _project(lon, lat, cx, cy, r)
            if c > 0:
                pts.append((x, y))
        if len(pts) > 1:
            d.line(pts, fill=(255, 255, 255), width=1)
    for lat in (-60, -30, 0, 30, 60):
        pts = []
        for lon in range(-180, 181, 4):
            x, y, c = _project(lon, lat, cx, cy, r)
            if c > 0:
                pts.append((x, y))
        if len(pts) > 1:
            d.line(pts, fill=(255, 255, 255), width=1)
    # day/night terminator: dark gradient on the right side, clipped to disc
    grad = Image.new("RGBA", img.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    for xx in range(cx - r, cx + r + 1):
        t = (xx - (cx - r)) / (2 * r)
        a = int(120 * max(0.0, (t - 0.45) / 0.55) ** 1.5)
        if a:
            gd.line([(xx, cy - r), (xx, cy + r)], fill=(8, 14, 30, a))
    grad.putalpha(Image.composite(grad.split()[3],
                                  Image.new("L", img.size, 0), smask))
    img.paste(Image.alpha_composite(img.convert("RGBA"), grad).convert("RGB"),
              (0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(30, 40, 56), width=2)
    # pins (clustered Middle East pins get leader-line offsets)
    OFFSETS = {1: (-6, -8), 2: (16, -16), 5: (2, -18), 6: (-16, -10),
               7: (18, 0), 8: (14, 12), 10: (-14, 2), 13: (0, 20)}
    fnum = F("sans_b", 7)
    for num, lon, lat in pins:
        x, y, c = _project(lon, lat, cx, cy, r)
        far = c < 0.02
        if far:
            # clamp to the limb along the direction from centre
            dx, dy = x - cx, y - cy
            norm = math.hypot(dx, dy) or 1
            x = cx + dx / norm * (r - 3)
            y = cy + dy / norm * (r - 3)
            d.ellipse([x - 6, y - 6, x + 6, y + 6], outline=(255, 255, 255),
                      width=1)
            d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=(255, 255, 255),
                      outline=RED, width=1)
            d.text((x - 2, y - 4), str(num), font=fnum, fill=RED)
        else:
            bx, by = x, y
            if num in OFFSETS:
                ox, oy = OFFSETS[num]
                bx, by = x + ox, y + oy
                d.line([(x, y), (bx, by)], fill=(255, 255, 255), width=1)
                d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=RED,
                          outline=(255, 255, 255), width=1)
            d.ellipse([bx - 5, by - 5, bx + 5, by + 5], fill=RED,
                      outline=(255, 255, 255), width=1)
            d.text((bx - 2, by - 4), str(num), font=fnum,
                   fill=(255, 255, 255))


# ================= scene data (all verified 5 Dec 2026) =================
SCENES = [
    dict(num=1, painter=scene_ukraine, size="large",
         tag="EUROPE · WAR IN UKRAINE",
         headline="Russian strikes kill 12 as Kyiv dam takes a hit",
         deck="Four dead in the capital and Kaniv; 25 cruise missiles shot "
              "down and 123 drones launched. Power cut as the dam closes.",
         why="Ukraine needs more Patriots to hold the power grid.",
         source="AP · REUTERS", trust="CONFIRMED", pin=(50.45, 30.52)),
    dict(num=2, painter=scene_rekodiq, size="large",
         tag="PAKISTAN · REKO DIQ",
         headline="Siege ends at Reko Diq mine; eight hostages executed",
         deck="Gunmen stormed the Barrick gold-copper camp overnight; seven "
              "attackers and a soldier were killed. Over 1,000 staff fled.",
         why="The raid hits one of the world's biggest copper deposits.",
         source="AP · AFP", trust="CONFIRMED", pin=(29.0, 62.5)),
    dict(num=3, painter=scene_forthood, size="large",
         tag="USA · JUSTICE",
         headline="Fort Hood gunman executed by firing squad",
         deck="Nidal Hasan, who killed 13 in 2009, was pronounced dead at "
              "1:17 p.m. The first US military execution since 1961.",
         why="First firing-squad execution since 1945.",
         source="AP · CNN", trust="OFFICIAL", pin=(31.13, -97.78)),
    dict(num=4, painter=scene_gambia, size="medium",
         tag="THE GAMBIA · ELECTION",
         headline="Gambia votes as Barrow seeks a third term",
         deck="Polls opened at 08:00 for 1.15m voters at 1,773 stations. "
              "Results due Sunday.",
         why="A third term tests the democracy.",
         source="AFP · REUTERS", trust="CONFIRMED", pin=(13.45, -16.58)),
    dict(num=5, painter=scene_gaza, size="medium",
         tag="GAZA · WEATHER",
         headline="Storms flood 12 Gaza displacement camps",
         deck="More than 4,000 hit overnight as rain swamps tents; WHO "
              "warns meningitis cases quadrupled.",
         why="1.4m Gazans still live in tents.",
         source="AP · WHO", trust="REPORTED", pin=(31.5, 34.47)),
    dict(num=6, painter=scene_houthi, size="medium",
         tag="SAUDI ARABIA · RED SEA",
         headline="Third night of Houthi fire aimed at Riyadh",
         deck="A missile and drones were intercepted; a pier at Farasan "
              "port was hit, with limited damage.",
         why="Three straight nights raise costs.",
         source="SPA · AP", trust="OFFICIAL",
         pin=(24.71, 46.68)),
    dict(num=7, painter=scene_tankers, size="medium",
         tag="IRAN · STRAIT OF HORMUZ",
         headline="Five tankers ablaze in the Strait of Hormuz",
         deck="Iran's navy says the vessels caught fire in ship-to-ship "
              "transfers. AP could not verify it.",
         why="The strait carries a fifth of oil.",
         source="IRGC NAVY · AP", trust="CLAIM", pin=(26.5, 56.3)),
    dict(num=8, painter=scene_doha, size="medium",
         tag="QATAR · DIPLOMACY",
         headline="Doha Forum opens under the banner of trust",
         deck="The 24th edition gathers 6,750 people from 126 countries; "
              "Guterres takes the Forum Award.",
         why="Qatar pitches dialogue over war.",
         source="QNA · AFP", trust="OFFICIAL", pin=(25.29, 51.53)),
    dict(num=9, painter=scene_venezuela, size="small",
         tag="VENEZUELA · POLITICS",
         headline="Stones thrown at Machado's convoy",
         deck="",
         why="First threat since her return.",
         source="AP · REUTERS", trust="REPORTED", pin=(10.07, -69.3)),
    dict(num=10, painter=scene_greece, size="small",
         tag="GREECE · CYBER",
         headline="Cyber-attack takes tax portal offline",
         deck="",
         why="No evidence of a North Korea link.",
         source="REUTERS · AP", trust="REPORTED", pin=(37.98, 23.73)),
    dict(num=11, painter=scene_chelsea, size="small",
         tag="ENGLAND · FOOTBALL",
         headline="Chelsea sweep 10-man Liverpool aside, 3–0",
         deck="",
         why="Alonso beats his old club.",
         source="BBC SPORT", trust="CONFIRMED", pin=(51.5, -0.13)),
    dict(num=12, painter=scene_uganda, size="small",
         tag="UGANDA · ROADS",
         headline="Ten killed as bus and taxi collide in Kassanda",
         deck="",
         why="Calls grow for tougher road safety.",
         source="UGANDA POLICE", trust="OFFICIAL", pin=(0.55, 31.8)),
    dict(num=13, painter=scene_f1, size="small",
         tag="ABU DHABI · FORMULA 1",
         headline="Hadjar takes a maiden pole in Abu Dhabi",
         deck="",
         why="A first pole caps a breakthrough.",
         source="FORMULA 1 · AP", trust="CONFIRMED", pin=(24.45, 54.38)),
]

NUMBERS = [
    ("12", "KILLED IN RUSSIAN STRIKES"),
    ("8", "HOSTAGES DEAD AT REKO DIQ"),
    ("1961", "LAST US MILITARY EXECUTION"),
    ("5", "TANKERS IRAN SAYS EXPLODED"),
    ("123", "RUSSIAN DRONES LAUNCHED"),
    ("7", "CANDIDATES ON GAMBIA'S BALLOT"),
]

TIMELINE = [
    ("00:29", "Houthi missile downed"),
    ("08:00", "Gambia polls open"),
    ("10:00", "Hadjar on pole"),
    ("12:30", "Chelsea v Liverpool"),
    ("17:00", "Gambia polls close"),
    ("19:17", "Hasan executed"),
]

ALSO = [
    "Kaniv dam damaged; traffic suspended",
    "Zaporizhzhia plant back on diesel power",
    "Separatists claim Reko Diq raid; 1,000+ evacuated",
    "Hezbollah vows an \u201cindefinite\u201d campaign",
    "Eisenkot faces 6 Dec deadline to form a government",
    "Serbia students: next government would halt arms to Israel",
    "Pro-Palestine march fills Rome",
    "Brazil court weighs law that could cut Bolsonaro's term",
    "Mangione asks for a 25-year maximum sentence",
    "Chicago Med actress Marylynn Barrett dies at 48",
    "Araghchi urges a negotiated solution on Iran",
    "Bolivia diesel strike enters day six",
    "Gales and hail hit KwaZulu-Natal",
    "Landslide in Kunar kills three",
    "Migrant boat capsizes off Mauritania",
    "Bitcoin slides toward $42,000",
    "Nauru orders HIV tests for Fiji travellers",
]


def fit_lines(d, text, font, max_w, max_lines):
    lines = wrap(d, text, font, max_w)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        while lines and tw(d, lines[-1] + " …", font) > max_w:
            lines[-1] = lines[-1][:-1]
        lines[-1] = lines[-1] + " …"
    return lines


def scene_card(img, box, s):
    x0, y0, x1, y1 = box
    w = x1 - x0
    raised(img, box)
    d = ImageDraw.Draw(img)
    size = s["size"]
    # art heights and text geometry per size (deck 3 lines large/medium)
    if size == "large":
        art_h, tag_y, head_y, head_lh, head_sz = 90, 96, 108, 16, 15
        deck_y, deck_lh, deck_n = 140, 12, 3
        why_y, src_y = 176, 189
    elif size == "medium":
        art_h, tag_y, head_y, head_lh, head_sz = 76, 81, 92, 14, 13
        deck_y, deck_lh, deck_n = 120, 11, 3
        why_y, src_y = 153, 166
    else:
        art_h, tag_y, head_y, head_lh, head_sz = 62, 67, 77, 13, 12
        deck_y, deck_lh, deck_n = 0, 0, 0
        why_y, src_y = 103, 116
    tile = Image.new("RGB", (w - 2, art_h))
    s["painter"](tile, w - 2, art_h)
    mask = Image.new("L", (w - 2, art_h), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle([0, 0, w - 3, art_h - 1], radius=4, fill=255)
    img.paste(tile, (x0 + 1, y0 + 1), mask)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([x0, y0, x1, y1], radius=4, outline=BORDER, width=1)
    # number badge on the art
    br = 11 if size == "large" else 9
    bx, by = x0 + 16, y0 + 16
    d.ellipse([bx - br, by - br, bx + br, by + br], fill=RED,
              outline=(255, 255, 255), width=2)
    fn = F("sans_b", 11 if size == "large" else 9)
    nw = tw(d, str(s["num"]), fn)
    d.text((bx - nw / 2, by - br + (3 if size == "large" else 2)),
           str(s["num"]), font=fn, fill=(255, 255, 255))
    # text block
    tx = x0 + 8
    tw_ = w - 16
    d.text((tx, y0 + tag_y), s["tag"], font=F("sans_b", 9 if size == "large" else 8),
           fill=RED)
    y = y0 + head_y
    for ln in fit_lines(d, s["headline"], F("serif_b", head_sz), tw_, 2):
        d.text((tx, y), ln, font=F("serif_b", head_sz), fill=INK)
        y += head_lh
    if deck_n:
        y = y0 + deck_y
        for ln in fit_lines(d, s["deck"], F("serif", 10), tw_, deck_n):
            d.text((tx, y), ln, font=F("serif", 10), fill=(52, 48, 42))
            y += deck_lh
    # WHY line: red bold label + italic content, one line
    wy = y0 + why_y
    fwhy = F("serif_i", 9)
    fwhy_b = F("sans_b", 8)
    lab = "WHY "
    lw = tw(d, lab, fwhy_b)
    d.text((tx, wy), lab, font=fwhy_b, fill=RED)
    why_txt = s["why"]
    avail = tw_ - lw
    while tw(d, why_txt, fwhy) > avail and len(why_txt) > 4:
        why_txt = why_txt[:-1]
    if why_txt != s["why"]:
        why_txt = why_txt.rstrip(" ,;") + "…"
    d.text((tx + lw, wy), why_txt, font=fwhy, fill=MUTED)
    # source line + trust chip (source truncated to fit beside the chip)
    sy = y0 + src_y
    fsrc = F("sans", 8)
    cw = int(tw(d, s["trust"], F("sans_b", 8))) + 10
    src = s["source"] + " · 5 DEC"
    while tw(d, src, fsrc) > tw_ - cw - 8 and len(src) > 4:
        src = src[:-1]
    if src != s["source"] + " · 5 DEC":
        src = src.rstrip(" ,·") + "…"
    d.text((tx, sy), src, font=fsrc, fill=MUTED)
    chip(d, x1 - 6 - cw, sy - 1, s["trust"], CHIP_COLORS[s["trust"]])


def build():
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)
    # paper texture: faint horizontal fibres
    rng = random.Random(7)
    for _ in range(900):
        x = rng.randint(0, W)
        y = rng.randint(0, H)
        d.point((x, y), fill=(232, 224, 204))
    # ---- masthead ----
    d.line([(14, 6), (1010, 6)], fill=INK, width=2)
    d.line([(14, 9), (1010, 9)], fill=INK, width=1)
    mast = "THE WORLD IN ONE DAY"
    fm = F("serif_blk", 44)
    mw = tw(d, mast, fm)
    bevel_text(d, ((W - mw) / 2, 10), mast, fm, face=INK,
               edge=(140, 110, 70), dx=2, dy=1)
    d.text((14, 60), "SATURDAY EDITION · 30 STORIES · 6 CONTINENTS",
           font=F("sans_b", 10), fill=INK)
    right = "ALL FROM 5 DEC 2026 · TIMES UTC"
    d.text((1010 - tw(d, right, F("sans_b", 10)), 60), right,
           font=F("sans_b", 10), fill=INK)
    d.line([(14, 72), (1010, 72)], fill=GOLD, width=1)
    # ---- red strip ----
    raised(img, (14, 76, 1010, 94), fill=RED, r=2, sh=2, border=RED_DK)
    d = ImageDraw.Draw(img)
    strip = ("EVERY STORY ON THIS PAGE HAPPENED OR WAS FIRST REPORTED ON "
             "SATURDAY 5 DECEMBER 2026")
    fs = F("sans_b", 11)
    d.text(((W - tw(d, strip, fs)) / 2, 81), strip, font=fs,
           fill=(255, 255, 255))
    # ---- date headline ----
    fd = F("serif_b", 42)
    p1, p2, p3 = "Saturday ", "5", " December 2026"
    total = tw(d, p1, fd) + tw(d, p2, fd) + tw(d, p3, fd)
    x = (W - total) / 2
    # Date at y=90 (was 98) and subhead at y=145 (was 142): the "y"
    # descender of "Saturday" (ink to y=152) struck through the subhead
    # (ink from y=146) — a 6px overlap. Split the fix: date up 8 so its
    # descender ends at y=144, subhead down 3 so its top ink starts at
    # y=149 — 4 clean rows between them, and the subhead (bottom ink
    # y=161) still clears the numbers label (top ink y=164).
    d.text((x, 90), p1, font=fd, fill=INK)
    x += tw(d, p1, fd)
    d.text((x, 90), p2, font=fd, fill=GOLD)
    x += tw(d, p2, fd)
    d.text((x, 90), p3, font=fd, fill=INK)
    sub = ("Russian strikes kill 12 · US executes Fort Hood gunman · "
           "Reko Diq mine siege ends · Gambia votes")
    fsub = F("serif_i", 13)
    d.text(((W - tw(d, sub, fsub)) / 2, 145), sub, font=fsub, fill=(52, 48, 42))
    # ---- numbers strip ----
    d.text((14, 162), "SATURDAY IN NUMBERS", font=F("sans_b", 9), fill=RED)
    d.text((1010 - tw(d, "ALL FIGURES FROM 5 DECEMBER 2026", F("sans", 8)), 163),
           "ALL FIGURES FROM 5 DECEMBER 2026", font=F("sans", 8), fill=MUTED)
    cw = 159
    for i, (num, label) in enumerate(NUMBERS):
        x0 = 14 + i * (cw + 8)
        raised(img, (x0, 176, x0 + cw, 214))
        d = ImageDraw.Draw(img)
        fn = F("serif_b", 18)
        d.text((x0 + (cw - tw(d, num, fn)) / 2, 179), num, font=fn, fill=INK)
        fl = F("sans", 8)
        lab = label if tw(d, label, fl) <= cw - 10 else label
        d.text((x0 + (cw - tw(d, lab, fl)) / 2, 200), lab, font=fl,
               fill=MUTED)
    # ---- timeline rail ----
    raised(img, (14, 220, 1010, 256))
    d = ImageDraw.Draw(img)
    d.text((24, 226), "THE DAY IN UTC", font=F("sans_b", 9), fill=RED)
    d.line([(150, 243), (1000, 243)], fill=BORDER, width=2)
    for i, (t, label) in enumerate(TIMELINE):
        sx = 150 + (i + 0.5) * (850 / 6)
        d.ellipse([sx - 4, 239, sx + 4, 247], fill=RED,
                  outline=(255, 255, 255), width=1)
        ft = F("sans_b", 10)
        d.text((sx - tw(d, t, ft) / 2, 226), t, font=ft, fill=INK)
        fl = F("sans", 8)
        d.text((sx - tw(d, label, fl) / 2, 249), label, font=fl,
               fill=(52, 48, 42))
    # ---- scenes ----
    for i, s in enumerate(SCENES[:3]):
        scene_card(img, (14 + i * 337, 262, 14 + i * 337 + 322, 462), s)
    for i, s in enumerate(SCENES[3:8]):
        scene_card(img, (14 + i * 201, 468, 14 + i * 201 + 191, 648), s)
    for i, s in enumerate(SCENES[8:13]):
        scene_card(img, (14 + i * 201, 654, 14 + i * 201 + 191, 784), s)
    # ---- globe + also ----
    raised(img, (14, 790, 330, 938))
    d = ImageDraw.Draw(img)
    d.text((172 - tw(d, "WHERE IT HAPPENED · PINS 1–13", F("sans_b", 9)) / 2,
            796), "WHERE IT HAPPENED · PINS 1–13", font=F("sans_b", 9),
           fill=RED)
    draw_globe(img, (28, 812, 316, 936),
               [(s["num"], s["pin"][1], s["pin"][0]) for s in SCENES])
    raised(img, (338, 790, 1010, 938))
    d = ImageDraw.Draw(img)
    d.text((348, 796), "ALSO ON SATURDAY 5 DECEMBER — 17 MORE",
           font=F("sans_b", 9), fill=RED)
    fa = F("serif", 10)
    col1, col2 = ALSO[:9], ALSO[9:]
    for j, item in enumerate(col1):
        d.text((348, 814 + j * 13), "·  " + item, font=fa, fill=(52, 48, 42))
    for j, item in enumerate(col2):
        d.text((674, 814 + j * 13), "·  " + item, font=fa, fill=(52, 48, 42))
    # ---- date check ----
    raised(img, (14, 944, 1010, 994), fill=(250, 246, 236))
    d = ImageDraw.Draw(img)
    d.rectangle([14, 944, 20, 994], fill=RED)
    fdc = F("serif", 10)
    l1 = ("DATE CHECK — NOT 5 DEC:  F-16 down near Hormuz (4 Dec) · "
          "Fujian tunnel fire, 26 dead (4 Dec) · Sarov blast, 5 dead "
          "(4 Dec) · Shiveluch erupts (4 Dec) · Bolton sentenced (4 Dec)")
    d.text((28, 950), l1, font=fdc, fill=INK)
    l2 = ("Sydney heat peaked Fri 4 Dec · Papua toll since Tue · Buffett "
          "died 1 Dec · Alaska quake 29–30 Nov · Somali hijack 28 Nov · "
          "González returned Thu 3 Dec")
    d.text((28, 964), l2, font=fdc, fill=INK)
    leg = ("CONFIRMED verified by two sources  ·  OFFICIAL government or "
           "organiser statement  ·  REPORTED single-source report  ·  "
           "CLAIM unverified")
    d.text((28, 978), leg, font=F("sans", 8), fill=MUTED)
    # ---- footer ----
    foot = ("A RECORD, NOT A FORECAST  ·  Sources: AP, Reuters, AFP, BBC, "
            "Al Jazeera, The Guardian, WSJ, CNN, local press  ·  All times UTC")
    ff = F("sans", 8)
    d.text(((W - tw(d, foot, ff)) / 2, 1000), foot, font=ff, fill=MUTED)
    d.line([(14, 1014), (1010, 1014)], fill=BORDER, width=1)
    img.save(OUT, optimize=True)
    print("saved", OUT, os.path.getsize(OUT), "bytes")


if __name__ == "__main__":
    build()

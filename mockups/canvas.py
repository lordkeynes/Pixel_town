"""Shared canvas, palette and chrome for the Pixel Town mock-ups.

Everything renders at emery's real 200x228 and is snapped to Pebble's 64-colour
palette (4 levels per channel: 0, 85, 170, 255). Sky bands are copied verbatim
from pixel-city/src/c/main.c get_sky_colors() so downtown sits in the same
world as the skyline, the mountain and the farm.
"""
import math
from PIL import Image, ImageDraw, ImageFont

W, H = 200, 228
FONT_DIR = '/usr/share/fonts/truetype/dejavu/'


def snap(c):
    """Truncate a colour to the Pebble palette the way GColorFromRGB does."""
    return tuple((v >> 6) * 85 for v in c)


BLACK = (0, 0, 0)
WHITE = (255, 255, 255)

# Sky bands, copied verbatim from pixel-city src/c/main.c get_sky_colors().
SKY = {
    'day':   ((0, 85, 255), (85, 170, 255), (170, 170, 255)),
    'dusk':  ((85, 0, 85), (255, 85, 85), (255, 170, 0)),
    'night': ((0, 0, 0), (0, 0, 85), (0, 0, 170)),
}


class Canvas:
    def __init__(self):
        self.im = Image.new('RGB', (W, H), BLACK)
        self.px = self.im.load()

    def put(self, x, y, c):
        if 0 <= x < W and 0 <= y < H:
            self.px[int(x), int(y)] = snap(c)

    def vline(self, x, y0, y1, c):
        if not (0 <= x < W):
            return
        c = snap(c)
        for y in range(max(0, int(y0)), min(H, int(y1) + 1)):
            self.px[int(x), y] = c

    def hline(self, x0, x1, y, c):
        if not (0 <= y < H):
            return
        c = snap(c)
        for x in range(max(0, int(x0)), min(W, int(x1) + 1)):
            self.px[x, int(y)] = c

    def rect(self, x0, y0, x1, y1, c):
        for y in range(int(y0), int(y1) + 1):
            self.hline(x0, x1, y, c)

    def frame(self, x0, y0, x1, y1, c):
        self.hline(x0, x1, y0, c); self.hline(x0, x1, y1, c)
        self.vline(x0, y0, y1, c); self.vline(x1, y0, y1, c)

    def disc(self, cx, cy, r, c):
        for dy in range(-r, r + 1):
            hw = int(math.sqrt(max(0, r * r - dy * dy)))
            self.hline(cx - hw, cx + hw, cy + dy, c)


def draw_sky(cv, phase, bottom_y):
    """Three bands across the sky. The last band runs to the bottom of the
    frame rather than stopping at bottom_y — scenes paint ground over it, and
    anything they miss should be sky, not the black the canvas starts as."""
    top, mid, bot = SKY[phase]
    band = bottom_y // 3
    cv.rect(0, 0, W - 1, band - 1, top)
    cv.rect(0, band, W - 1, 2 * band - 1, mid)
    cv.rect(0, 2 * band, W - 1, H - 1, bot)


STARS = [(12, 14), (34, 8), (57, 22), (78, 11), (96, 27), (117, 9), (131, 24),
         (149, 15), (166, 30), (184, 12), (23, 40), (66, 44), (105, 47),
         (142, 41), (177, 50), (44, 60), (88, 66), (158, 63), (192, 38),
         (7, 55), (121, 60), (172, 74)]


def draw_stars(cv):
    for i, (x, y) in enumerate(STARS):
        cv.put(x, y, WHITE if i % 3 else (170, 170, 170))


def draw_sun(cv, cx, cy, r=12):
    cv.disc(cx, cy, r, (255, 255, 85))
    cv.disc(cx, cy, r - 3, (255, 255, 255))
    for a in range(0, 360, 45):
        dx, dy = math.cos(math.radians(a)), math.sin(math.radians(a))
        for t in (r + 2, r + 3):
            cv.put(round(cx + dx * t), round(cy + dy * t), (255, 255, 85))


def draw_moon(cv, cx, cy, r=11):
    for dy in range(-r, r + 1):
        hw = int(math.sqrt(max(0, r * r - dy * dy)))
        for dx in range(-hw, hw + 1):
            if dx < -hw * 0.35:
                continue
            cv.put(cx + dx, cy + dy, (255, 255, 170))
    for mx, my, mr in ((3, -3, 2), (-1, 3, 2), (5, 4, 1)):
        cv.disc(cx + mx, cy + my, mr, (170, 170, 85))


def draw_clouds(cv, y, phase, n=3):
    c = (255, 255, 255) if phase == 'day' else (170, 170, 170)
    for i in range(n):
        cx = 26 + i * 66
        cy = y + (i % 2) * 9
        for ox, r in ((-11, 5), (0, 8), (11, 6)):
            cv.disc(cx + ox, cy, r, c)
        cv.rect(cx - 16, cy, cx + 17, cy + 4, c)


def _font(name, size):
    return ImageFont.truetype(FONT_DIR + name, size)


def _outlined(d, xy, text, font, fill, outline=BLACK, w=1):
    x, y = xy
    for dx in range(-w, w + 1):
        for dy in range(-w, w + 1):
            if dx or dy:
                d.text((x + dx, y + dy), text, font=font, fill=outline)
    d.text((x, y), text, font=font, fill=fill)


def draw_chrome(cv, time_str='10:24', date_str='Fri Aug 21', sunrise='6:52',
                sunset='20:14', temp='72°', battery=80, layout='vista'):
    """Watch chrome, drawn last so we can see whether the scene survives
    having text on top of it. 'vista' matches pixel-mountain / pixel-farm."""
    d = ImageDraw.Draw(cv.im)
    f_small = _font('DejaVuSansCondensed-Bold.ttf', 13)
    f_clock = _font('DejaVuSans-Bold.ttf', 46)
    clock_y = 18 if layout == 'vista' else 35

    _outlined(d, (6, 0 if layout == 'vista' else 1), date_str, f_small, WHITE)

    bx, by = W - 32, 3 if layout == 'vista' else 5
    d.rectangle([bx + 1, by + 1, bx + 19, by + 8], outline=WHITE)
    d.rectangle([bx + 21, by + 3, bx + 22, by + 6], fill=WHITE)
    d.rectangle([bx + 2, by + 2, bx + 2 + int(17 * battery / 100), by + 7],
                fill=(85, 255, 85))

    bb = d.textbbox((0, 0), time_str, font=f_clock)
    _outlined(d, ((W - (bb[2] - bb[0])) // 2 - bb[0], clock_y - bb[1]),
              time_str, f_clock, WHITE, w=2)

    if layout == 'vista':
        y = H - 20
        _outlined(d, (6, y), '▲' + sunrise, f_small, (255, 255, 85))
        _outlined(d, (86, y), temp, f_small, WHITE)
        _outlined(d, (W - 66, y), '▼' + sunset, f_small, (255, 170, 85))
    else:
        _outlined(d, (16, 18), '▲' + sunrise, f_small, (255, 255, 85))
        _outlined(d, (W - 74, 18), '▼' + sunset, f_small, (255, 170, 85))
        _outlined(d, (6, H - 20), temp + ' Clear', f_small, WHITE)

    # ImageDraw wrote un-snapped antialiased pixels; force the frame back onto
    # the Pebble palette so nothing here is a colour the watch cannot show.
    px = cv.im.load()
    for y in range(H):
        for x in range(W):
            px[x, y] = snap(px[x, y])


_BAYER2 = ((0, 2), (3, 1))


def dither(x, y, level):
    """level 0..4 -> 0%, 25%, 50%, 75%, 100% coverage on a 2x2 grid."""
    return _BAYER2[y & 1][x & 1] < level


def noise(x, y, seed=0):
    n = math.sin(x * 127.1 + y * 311.7 + seed * 74.7) * 43758.5453
    return n - math.floor(n)


def darken(c, steps=1):
    return tuple(max(0, v - 85 * steps) for v in c)


def lighten(c, steps=1):
    return tuple(min(255, ((v // 85) + steps) * 85) for v in c)

"""Candidate holiday dressings for the Pixel Town Main Street row.

Every scene here is the SAME storefront row from scenes.py with decoration
layered on top — which is how it would work on the watch too, so these are
honest previews of the real cost rather than bespoke illustrations. No shop
moves, no facade is repainted; the row underneath is untouched.

    python3 render_holidays.py     # -> shots_holiday/*.png and _compare.png

Where decoration is allowed to go, and why:

    y  70..96    sky            fireworks, bats, a banner strung across
    y  96..120   cornice band   string lights, garland, swag bunting, snow
    y 120..145   upper storey   wreaths and cut-outs inside the window panes
    y 148..160   SIGN BOARDS    nothing, ever
    y 162..168   awning
    y 169..189   display glass  trees, hearts, cobwebs behind the glass
    y 194..205   sidewalk       pumpkins, cornstalks, presents, a tree
    y 206..228   street         nothing — the sunrise/sunset row lives here

The sign band is the hard rule. It is the only thing on the face that has to
be *read*, and every earlier pass that let something drift into it — a lamp
globe, a tree crown — cost legibility. Decoration goes above it or below it.
"""
import math

import font
from canvas import W, H, dither, darken, lighten, BLACK, WHITE
from scenes import (GROUND_Y, STREET_Y, ROW, scene_main_street, LIT_WIN)

PHASES = ('day', 'dusk', 'night')


def lights_on(phase):
    return phase != 'day'


# ============================================================================
# DECORATION PRIMITIVES
# ============================================================================


def swag(cv, x0, x1, y, colours, depth=5):
    """Fabric bunting swagged in shallow arcs along a facade.

    Arc rather than straight: a flat band of colour under a cornice reads as a
    painted stripe, and the whole point of bunting is that it hangs.
    """
    span = x1 - x0
    n = max(1, span // 14)
    seg = span / n
    for i in range(n):
        c = colours[i % len(colours)]
        sx = x0 + seg * i
        for k in range(int(seg) + 1):
            t = k / max(1, seg)
            dy = int(math.sin(t * math.pi) * depth)
            x = int(sx + k)
            cv.vline(x, y, y + dy, c)
            cv.put(x, y + dy, darken(c))
        cv.vline(int(sx), y, y + 2, darken(c))          # gather at each end


def pennants(cv, y, colours, phase, x0=0, x1=W - 1, sag=6):
    """Triangular pennant flags on a catenary — the classic Main Street
    string, run right across the street between the buildings."""
    line = (85, 85, 85) if phase == 'day' else BLACK
    span = x1 - x0
    for x in range(x0, x1 + 1):
        t = (x - x0) / span
        cv.put(x, y + int(math.sin(t * math.pi) * sag), line)
    step = 12
    for i, sx in enumerate(range(x0 + 4, x1 - 6, step)):
        t = (sx - x0) / span
        top = y + int(math.sin(t * math.pi) * sag)
        c = colours[i % len(colours)]
        for k in range(7):                              # tapering triangle
            hw = (7 - k) // 2
            cv.hline(sx - hw + 3, sx + hw + 3, top + 1 + k, c)


def string_lights(cv, y, phase, x0=0, x1=W - 1, sag=4, colours=None):
    """A wire with bulbs. Dark grey by day; at night each bulb gets a one-pixel
    halo, which is the entire reason to have them."""
    colours = colours or [(255, 0, 0), (0, 170, 0), (255, 255, 85), (85, 170, 255)]
    wire = (85, 85, 85) if phase == 'day' else (0, 0, 0)
    span = max(1, x1 - x0)
    for x in range(x0, x1 + 1):
        cv.put(x, y + int(math.sin((x - x0) / span * math.pi) * sag), wire)
    for i, sx in enumerate(range(x0 + 3, x1 - 2, 7)):
        by = y + int(math.sin((sx - x0) / span * math.pi) * sag) + 1
        c = colours[i % len(colours)]
        if not lights_on(phase):
            c = darken(c)
        cv.put(sx, by, c)
        cv.put(sx, by + 1, c)
        if lights_on(phase):
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 2)):
                if dither(sx + dx, by + dy, 2):
                    cv.put(sx + dx, by + dy, c)


def wreath(cv, cx, cy, r, phase, bow=(255, 0, 0)):
    dark = (0, 85, 0) if phase != 'night' else (0, 85, 0)
    light = (0, 170, 0) if phase == 'day' else (0, 85, 0)
    for a in range(0, 360, 12):
        rad = math.radians(a)
        x, y = cx + math.cos(rad) * r, cy + math.sin(rad) * r
        cv.disc(round(x), round(y), 1, dark if a % 24 else light)
    cv.put(cx - 1, cy + r, bow)
    cv.put(cx + 1, cy + r, bow)
    cv.put(cx, cy + r + 1, bow)


def garland_post(cv, x, ground_y, h, phase, bow=(255, 0, 0)):
    """Evergreen rope spiralled up a lamppost."""
    dark = (0, 85, 0)
    light = (0, 170, 0) if phase == 'day' else (0, 85, 0)
    top = ground_y - h + 6
    for k in range(0, h - 8):
        y = ground_y - 2 - k
        dx = int(math.sin(k * 0.55) * 2)
        cv.put(x + dx, y, light if k % 3 else dark)
        cv.put(x + dx + 1, y, dark)
    cv.hline(x - 2, x + 2, top, bow)
    cv.put(x - 3, top - 1, bow)
    cv.put(x + 3, top - 1, bow)


def pumpkin(cv, x, base_y, r=4, carved=False, phase='day'):
    body = (255, 170, 0)
    for dy in range(-r, r + 1):
        hw = int(math.sqrt(max(0, r * r - dy * dy)) * 1.15)
        cv.hline(x - hw, x + hw, base_y - r + dy, body)
    for dx in (-2, 2):                                   # ribs
        cv.vline(x + dx, base_y - 2 * r + 1, base_y - 1, darken(body))
    cv.vline(x, base_y - 2 * r - 1, base_y - 2 * r, (0, 85, 0))
    if carved:
        face = LIT_WIN if lights_on(phase) else (85, 0, 0)
        cv.put(x - 2, base_y - r - 1, face)
        cv.put(x + 2, base_y - r - 1, face)
        cv.hline(x - 2, x + 2, base_y - r + 2, face)
        cv.put(x - 1, base_y - r + 1, face)
        cv.put(x + 1, base_y - r + 1, face)


def cornstalk(cv, x, base_y, h=16):
    tan, dark = (255, 255, 85), (170, 170, 0)
    for i, dx in enumerate((-2, 0, 2)):
        for k in range(h):
            cv.put(x + dx + int(math.sin(k * 0.3) * (1 + i % 2)), base_y - k,
                   tan if k % 2 else dark)
    cv.hline(x - 3, x + 3, base_y - h // 2, (170, 85, 0))   # twine


def cobweb(cv, x, y, size=7, c=(170, 170, 170)):
    """A corner web — two radials and two arcs, tucked into a window corner."""
    for k in range(size):
        cv.put(x + k, y, c)
        cv.put(x, y + k, c)
        cv.put(x + k, y + k, c)
    for r in (3, 6):
        for k in range(r + 1):
            cv.put(x + k, y + (r - k), c)


def bat(cv, x, y):
    cv.put(x - 3, y); cv.put(x + 3, y)
    cv.hline(x - 3, x - 1, y + 1, BLACK)
    cv.hline(x + 1, x + 3, y + 1, BLACK)
    cv.hline(x - 1, x + 1, y + 2, BLACK)


def _bat(cv, x, y):
    for dx in (-3, 3):
        cv.put(x + dx, y, BLACK)
    cv.hline(x - 3, x + 3, y + 1, BLACK)
    cv.hline(x - 1, x + 1, y + 2, BLACK)


def heart(cv, cx, cy, c, r=3):
    for dy in range(-r, r + 1):
        for dx in range(-r - 1, r + 2):
            fx, fy = dx / (r + 1), dy / r
            if fy < 0:
                ok = ((abs(fx) - 0.5) ** 2 + fy ** 2) < 0.30
            else:
                ok = abs(fx) + fy < 1.0
            if ok:
                cv.put(cx + dx, cy + dy, c)


def shamrock(cv, cx, cy, c=(0, 170, 0)):
    for dx, dy in ((-2, -1), (2, -1), (0, -3)):
        cv.disc(cx + dx, cy + dy, 2, c)
    cv.vline(cx, cy + 1, cy + 4, (0, 85, 0))


def us_flag(cv, x, y, h=10):
    cv.vline(x, y, y + h, (85, 85, 0))                   # staff
    cv.rect(x + 1, y, x + 10, y + 2, (255, 0, 0))
    cv.rect(x + 1, y + 3, x + 10, y + 4, WHITE)
    cv.rect(x + 1, y + 5, x + 10, y + 6, (255, 0, 0))
    cv.rect(x + 1, y, x + 5, y + 3, (0, 0, 170))
    for dx, dy in ((2, 1), (4, 1), (3, 2)):
        cv.put(x + dx, y + dy, WHITE)


def firework(cv, cx, cy, r, colour, spokes=12):
    for a in range(0, 360, 360 // spokes):
        rad = math.radians(a)
        for t in range(r - 3, r + 1):
            cv.put(round(cx + math.cos(rad) * t), round(cy + math.sin(rad) * t),
                   colour if t < r else lighten(colour))
    cv.disc(cx, cy, 1, WHITE)


def banner_across(cv, y, text, bg, fg, phase):
    """A cloth banner strung over the street between two buildings — the most
    small-town device there is, and it carries actual words."""
    w = font.width(text) + 14
    x0 = (W - w) // 2
    x1 = x0 + w
    rope = (85, 85, 85) if phase == 'day' else BLACK
    cv.hline(0, x0, y - 2, rope)
    cv.hline(x1, W - 1, y - 2, rope)
    cv.rect(x0, y - 2, x1, y + 10, bg)
    cv.frame(x0, y - 2, x1, y + 10, darken(bg))
    for k in range(3):                                   # scalloped hem
        for x in range(x0, x1 + 1, 6):
            cv.put(x + k, y + 11, darken(bg))
    font.draw_centered(cv, text, W // 2, y + 2, fg, shadow=darken(bg))


def xmas_tree(cv, x, base_y, h, phase):
    dark, light = (0, 85, 0), (0, 170, 0)
    tiers = 4
    for t in range(tiers):
        ty = base_y - 3 - (h - 6) * t // tiers
        hw = (h // 3) - t * (h // 12)
        for k in range((h - 6) // tiers + 2):
            half = max(0, hw - k * hw // ((h - 6) // tiers + 2))
            cv.hline(x - half, x + half, ty - k, light if k % 2 else dark)
    cv.rect(x - 1, base_y - 3, x + 1, base_y, (85, 85, 0))    # trunk
    cols = [(255, 0, 0), (255, 255, 85), (85, 170, 255), (255, 255, 255)]
    i = 0
    for k in range(4, h - 4, 3):
        for dx in (-3, 3):
            c = cols[i % len(cols)]
            if not lights_on(phase):
                c = darken(c)
            cv.put(x + dx + (k % 3) - 1, base_y - k, c)
            i += 1
    star = (255, 255, 85) if lights_on(phase) else (255, 255, 0)
    cv.put(x, base_y - h, star)
    cv.hline(x - 1, x + 1, base_y - h + 1, star)


def present(cv, x, base_y, c, w=7, h=6):
    cv.rect(x, base_y - h, x + w, base_y, c)
    cv.vline(x + w // 2, base_y - h, base_y, (255, 255, 85))
    cv.hline(x, x + w, base_y - h + 2, (255, 255, 85))


def snow_dust(cv, y0, y1, seed=1):
    """A light fall of flakes over the scene, for the winter holidays."""
    for i in range(26):
        x = (i * 41 + seed * 13) % W
        y = y0 + (i * 29 + seed * 7) % max(1, (y1 - y0))
        cv.put(x, y, WHITE)


# ============================================================================
# THE HOLIDAY SCENES
# ============================================================================
#
# Each takes the finished Main Street row and dresses it. The lamppost x
# positions and shop spans come from scenes.ROW so they cannot drift apart.

LAMPS = (42, 122, 192)
SHOP_SPANS = [(x0, x1) for (x0, x1, *_rest) in ROW]

# Where a per-shop motif (wreath, heart, shamrock) hangs: in the display glass,
# not on the sign board.
#
# The first pass put these at GROUND_Y-36, which is y=158 — squarely inside the
# 148..160 sign band — and every shop name ended up with a wreath through it.
# The rule at the top of this file exists because it is so easy to break.
MOTIF_Y = GROUND_Y - 17          # y=177, mid display window


def _each_cornice(fn):
    """Run fn(x0, x1, roof) for every shop — decoration that follows the
    stepped roofline rather than one ruled line across the frame."""
    for (x0, x1, _c, roof, *_rest) in ROW:
        fn(x0, x1, roof)


def h_halloween(cv, phase):
    scene_main_street(cv, phase)
    pennants(cv, 88, [(255, 170, 0), (85, 0, 85), (0, 0, 0)], phase, 4, W - 4)
    _each_cornice(lambda x0, x1, roof: swag(
        cv, x0 + 2, x1 - 2, roof + 6, [(255, 170, 0), (85, 0, 85)], depth=4))
    for (x0, x1) in SHOP_SPANS[:4]:
        cobweb(cv, x0 + 5, GROUND_Y - 24, 7)
    for x, carved in ((16, True), (30, False), (108, True), (168, True), (182, False)):
        pumpkin(cv, x, GROUND_Y - 1, 4, carved, phase)
    if phase != 'day':
        for x, y in ((60, 78), (150, 84), (96, 70)):
            _bat(cv, x, y)


def h_thanksgiving(cv, phase):
    scene_main_street(cv, phase)
    for lx in LAMPS[:2]:
        cornstalk(cv, lx + 6, GROUND_Y - 1, 18)
    for x in (18, 32, 104, 116, 170, 184):
        pumpkin(cv, x, GROUND_Y - 1, 3 + (x % 2), False, phase)
    for (x0, x1) in SHOP_SPANS:
        wreath(cv, (x0 + x1) // 2, MOTIF_Y, 5, phase, bow=(170, 85, 0))
    _each_cornice(lambda x0, x1, roof: swag(
        cv, x0 + 2, x1 - 2, roof + 6, [(170, 85, 0), (255, 170, 0)], depth=3))


def h_christmas(cv, phase):
    scene_main_street(cv, phase)
    _each_cornice(lambda x0, x1, roof: string_lights(cv, roof + 6, phase,
                                                     x0 + 2, x1 - 2, sag=3))
    for lx in LAMPS:
        garland_post(cv, lx, GROUND_Y - 1, 38 if lx != 192 else 34, phase)
    for (x0, x1) in SHOP_SPANS:
        wreath(cv, (x0 + x1) // 2, MOTIF_Y, 5, phase)
    xmas_tree(cv, 100, GROUND_Y - 1, 30, phase)
    for x, c in ((88, (255, 0, 0)), (110, (0, 0, 170))):
        present(cv, x, GROUND_Y - 1, c)
    snow_dust(cv, 74, GROUND_Y - 6)


def h_new_year(cv, phase):
    scene_main_street(cv, phase)
    banner_across(cv, 104, "HAPPY NEW YEAR", (0, 0, 85), (255, 255, 85), phase)
    _each_cornice(lambda x0, x1, roof: string_lights(
        cv, roof + 6, phase, x0 + 2, x1 - 2, sag=3,
        colours=[(255, 255, 85), (255, 255, 255)]))
    if phase != 'day':
        firework(cv, 40, 82, 11, (255, 255, 85))
        firework(cv, 158, 76, 9, (255, 85, 85))
        firework(cv, 104, 88, 7, (85, 170, 255))
    snow_dust(cv, 74, GROUND_Y - 6, seed=3)


def h_valentines(cv, phase):
    scene_main_street(cv, phase)
    _each_cornice(lambda x0, x1, roof: swag(
        cv, x0 + 2, x1 - 2, roof + 6, [(255, 85, 85), (255, 255, 255)], depth=4))
    for (x0, x1) in SHOP_SPANS:
        heart(cv, (x0 + x1) // 2, MOTIF_Y, (255, 0, 0), 4)
    banner_across(cv, 100, "BE MINE", (255, 85, 85), (255, 255, 255), phase)


def h_fourth_july(cv, phase):
    scene_main_street(cv, phase)
    _each_cornice(lambda x0, x1, roof: swag(
        cv, x0 + 2, x1 - 2, roof + 6,
        [(255, 0, 0), (255, 255, 255), (0, 0, 170)], depth=5))
    for (x0, x1) in SHOP_SPANS:
        us_flag(cv, (x0 + x1) // 2 - 5, MOTIF_Y - 4)
    banner_across(cv, 100, "JULY 4TH", (170, 0, 0), (255, 255, 170), phase)
    if phase != 'day':
        firework(cv, 44, 80, 10, (255, 85, 85))
        firework(cv, 150, 74, 9, (85, 170, 255))
        firework(cv, 98, 90, 7, (255, 255, 255))


def _civic(cv, phase, title, bg):
    """Memorial Day and Labor Day are the same dressing with a different
    banner: bunting, pennants and a flag in every window. They were mocked up
    as one invented "Founder's Day" before it was pointed out that the town
    already has two real ones."""
    scene_main_street(cv, phase)
    banner_across(cv, 100, title, bg, (255, 255, 255), phase)
    pennants(cv, 88, [(255, 0, 0), (255, 255, 255), (0, 0, 170), (255, 255, 85)],
             phase, 4, W - 4, sag=4)
    _each_cornice(lambda x0, x1, roof: swag(
        cv, x0 + 2, x1 - 2, roof + 6,
        [(255, 0, 0), (255, 255, 255), (0, 0, 170)], depth=5))
    for (x0, x1) in SHOP_SPANS:
        us_flag(cv, (x0 + x1) // 2 - 5, MOTIF_Y - 4)


def h_memorial(cv, phase):
    _civic(cv, phase, "MEMORIAL DAY", (0, 0, 85))


def h_labor(cv, phase):
    _civic(cv, phase, "LABOR DAY", (0, 0, 85))


# The shipped roster, in calendar order. St Patrick's was dropped and the
# invented Founder's Day became Memorial and Labor Day.
HOLIDAYS = {
    "1_valentines":   ("Valentine's — Feb 11-17",  h_valentines),
    "2_memorial":     ("Memorial Day — long wknd", h_memorial),
    "3_fourth_july":  ("Fourth of July — Jul 1-7", h_fourth_july),
    "4_labor":        ("Labor Day — long wknd",    h_labor),
    "5_halloween":    ("Halloween — all October",  h_halloween),
    "6_thanksgiving": ("Thanksgiving — Thu +/-3",  h_thanksgiving),
    "7_christmas":    ("Christmas — all December", h_christmas),
    "8_new_year":     ("New Year — Dec 31 dark",   h_new_year),
}

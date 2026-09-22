"""The three candidate Pixel Town scenes.

Each paints a full 200x228 emery frame for a given sky phase, sharing sky,
sun/moon, star and chrome code from canvas.py — so the only thing that differs
between them is what fills the frame, which is the decision these mock-ups
exist to make.

  A  Main Street   — flat elevation of a storefront row, the classic
  B  Courthouse Sq — civic block with a working analog dial, park foreground
  C  Down the Street — one-point perspective looking along Main at dusk

Four rules the small-town look leans on:

  * The cornice line is the loudest horizontal in the frame, so it must not be
    level. A row of storefronts at one height is a wall; the same row with
    roofs stepping 98/108/116 is a town. Every building also varies in width.
  * Storefront bands are measured UP from the sidewalk, never down from the
    roof. Roof height varies per building and the ground floor does not — the
    first pass derived the sign band from the roof and it grew to 60px tall,
    swallowing the upper windows.
  * Every facade needs a 1px rim on both vertical edges. Without it, two
    neighbours sharing a brick tone melt into one wall.
  * Windows light up only at dusk and night, and never all of them. One lit
    window per building says "someone's still open" far better than a grid.
"""
import math
import font
from canvas import (W, H, Canvas, draw_sky, draw_stars, draw_sun, draw_moon,
                    draw_clouds, dither, noise, darken, lighten, BLACK, WHITE)

PHASES = ('day', 'dusk', 'night')


def celestial(cv, phase, day, dusk, night):
    if phase == 'day':
        draw_sun(cv, *day)
    elif phase == 'dusk':
        draw_sun(cv, *dusk)
    else:
        draw_stars(cv)
        draw_moon(cv, *night)


# ---------------------------------------------------------------- palettes ---
FACADE = {
    'brick_red':  {'day': (170, 85, 0),    'dusk': (170, 85, 0),   'night': (85, 0, 0)},
    'brick_dark': {'day': (85, 0, 0),      'dusk': (85, 0, 0),     'night': (85, 0, 0)},
    'cream':      {'day': (255, 255, 170), 'dusk': (255, 170, 85), 'night': (85, 85, 85)},
    'clapboard':  {'day': (85, 170, 170),  'dusk': (85, 85, 170),  'night': (0, 0, 85)},
    'sage':       {'day': (85, 170, 85),   'dusk': (85, 85, 0),    'night': (0, 85, 0)},
    'tan':        {'day': (255, 170, 85),  'dusk': (170, 85, 0),   'night': (85, 85, 0)},
    'ivory':      {'day': (255, 255, 255), 'dusk': (255, 170, 170), 'night': (85, 85, 170)},
}
ROOF     = {'day': (85, 85, 85),    'dusk': (85, 0, 85),     'night': (0, 0, 0)}
RIM      = {'day': (85, 0, 0),      'dusk': (0, 0, 0),       'night': (0, 0, 0)}
SIDEWALK = {'day': (170, 170, 170), 'dusk': (170, 170, 170), 'night': (85, 85, 85)}
CURB     = {'day': (85, 85, 85),    'dusk': (85, 0, 85),     'night': (0, 0, 0)}
STREET   = {'day': (85, 85, 85),    'dusk': (85, 0, 85),     'night': (0, 0, 0)}
LANE     = {'day': (255, 255, 85),  'dusk': (255, 255, 170), 'night': (170, 170, 85)}
GRASS    = {'day': (0, 170, 0),     'dusk': (0, 85, 0),      'night': (0, 85, 0)}
TREE     = {'day': ((0, 85, 0), (0, 170, 0)),
            'dusk': ((0, 85, 0), (85, 85, 0)),
            'night': ((0, 0, 0), (0, 85, 0))}
LIT_WIN  = (255, 255, 85)
DARK_WIN = {'day': (85, 170, 255), 'dusk': (85, 0, 85), 'night': (0, 0, 85)}


def wall_of(colour, phase):
    return FACADE[colour][phase]


# ============================================================================
# STOREFRONT
# ============================================================================
#
# Vertical bands, measured up from the sidewalk so they stay put no matter
# how tall the building is:
#
#   ground_y-4  .. ground_y     bulkhead (kick plate)
#   ground_y-25 .. ground_y-5   display window + door
#   ground_y-32 .. ground_y-26  awning (optional, overhangs 2px each side)
#   ground_y-46 .. ground_y-34  sign board  (13px: 5px letters + padding)
#   ground_y-48 .. ground_y-47  belt course
#   roof_y+cap  .. ground_y-49  upper storey (windows if >= 20px of room)

BULK_H, DISP_TOP, AWN_TOP, SIGN_TOP, SIGN_BOT, BELT = 4, 25, 32, 46, 34, 48


def storefront(cv, x0, x1, roof_y, ground_y, phase, colour='brick_red',
               name=None, sign=None, awning=None, lit=(), cornice='flat',
               ghost=None, blade=None, shop_lit=None):
    """`lit` is which UPPER-storey windows are on — the flats above the shop.
    `shop_lit` is whether the DISPLAY GLASS is on, which is a different
    question: it means the shop is open, not that someone is home. Pass it
    explicitly and the two can diverge, which is the whole point — at 22:00 the
    flats are lit and the shops are shut."""
    wall = wall_of(colour, phase)
    trim = darken(wall)
    rim = RIM[phase]
    dark_win = DARK_WIN[phase]
    night_side = phase != 'day'
    if shop_lit is None:
        shop_lit = bool(lit) and night_side

    cv.rect(x0, roof_y, x1, ground_y, wall)

    # --- cornice -----------------------------------------------------------
    cap = _cornice(cv, x0, x1, roof_y, phase, cornice)

    # --- upper storey ------------------------------------------------------
    up_top, up_bot = roof_y + cap + 2, ground_y - BELT - 1
    if up_bot - up_top >= 20:
        # A faded painted advertisement on the brick, above the windows.
        if ghost and up_bot - up_top >= 34:
            gy = up_top + 2
            _ghost_sign(cv, ghost, (x0 + x1) // 2, gy, wall, phase)
            up_top += 10
        _upper_windows(cv, x0, x1, up_top, up_bot, wall, dark_win,
                       lit, phase)

    # --- belt course + sign board -----------------------------------------
    cv.hline(x0 + 1, x1 - 1, ground_y - BELT, trim)
    cv.hline(x0 + 1, x1 - 1, ground_y - BELT + 1, trim)

    if sign is not None:
        sign_bg, sign_fg = sign
        # Signs are the one thing that stays lit around the clock in a town
        # this size — a dark board at night just reads as a hole in the wall.
        if phase == 'night':
            sign_bg = darken(sign_bg)
        sy0, sy1 = ground_y - SIGN_TOP, ground_y - SIGN_BOT
        cv.rect(x0 + 2, sy0, x1 - 2, sy1, sign_bg)
        cv.frame(x0 + 2, sy0, x1 - 2, sy1, darken(sign_bg))
        if name:
            font.draw_centered(cv, name, (x0 + x1) // 2, sy0 + 4, sign_fg,
                               shadow=darken(sign_bg))

    # --- awning ------------------------------------------------------------
    if awning is not None:
        _awning(cv, x0, x1, ground_y - AWN_TOP, ground_y - DISP_TOP - 1,
                awning, phase)

    # --- ground floor ------------------------------------------------------
    _shopfront(cv, x0, x1, ground_y, wall, trim, dark_win,
               lit=shop_lit, phase=phase)

    # --- vertical rims: the line that keeps the row from becoming one wall --
    cv.vline(x0, roof_y, ground_y, rim)
    cv.vline(x1, roof_y, ground_y, rim)

    # --- projecting blade sign --------------------------------------------
    if blade is not None:
        _blade_sign(cv, x0 + 4, ground_y - 60, blade, phase)


def _cornice(cv, x0, x1, y, phase, style):
    """Returns the height consumed below roof_y."""
    roof, rim = ROOF[phase], RIM[phase]
    if style == 'stepped':
        cv.rect(x0 - 1, y, x1 + 1, y + 3, roof)
        mid = (x0 + x1) // 2
        cv.rect(mid - 7, y - 4, mid + 7, y + 3, roof)     # raised centre block
        cv.frame(mid - 7, y - 4, mid + 7, y - 1, rim)
        cv.hline(x0 - 1, x1 + 1, y, rim)
        return 4
    if style == 'peak':
        cv.rect(x0 - 1, y, x1 + 1, y + 3, roof)
        mid = (x0 + x1) // 2
        for k in range(8):                                 # small pediment
            hw = 10 - k
            cv.hline(mid - hw, mid + hw, y - k, roof)
            cv.put(mid - hw, y - k, rim)
            cv.put(mid + hw, y - k, rim)
        return 4
    if style == 'dentil':
        cv.rect(x0 - 1, y, x1 + 1, y + 2, roof)
        for x in range(x0, x1 + 1, 3):                     # dentil teeth
            cv.put(x, y + 3, roof)
            cv.put(x + 1, y + 3, roof)
        cv.hline(x0 - 1, x1 + 1, y, rim)
        return 4
    cv.rect(x0 - 1, y, x1 + 1, y + 3, roof)
    cv.hline(x0 - 1, x1 + 1, y, rim)
    return 4


def _upper_windows(cv, x0, x1, y0, y1, wall, dark_win, lit, phase):
    """Two (or three, on a wide building) tall sash windows with a sill."""
    trim = darken(wall)
    span = x1 - x0
    n = 3 if span >= 44 else 2
    pad = 5
    gap = 5
    ww = (span - 2 * pad - (n - 1) * gap) // n
    wh = min(24, y1 - y0 - 4)
    wy0 = y0 + 2
    wy1 = wy0 + wh
    for i in range(n):
        wx0 = x0 + pad + i * (ww + gap)
        wx1 = wx0 + ww - 1
        cv.rect(wx0 - 1, wy0 - 1, wx1 + 1, wy1 + 1, trim)
        on = i in lit
        cv.rect(wx0, wy0, wx1, wy1, LIT_WIN if on else dark_win)
        if not on:
            # Glass reflects the sky down to about the sash bar and goes dark
            # below it. Filled flat, every window on the street is the same
            # cyan rectangle and the row reads as tile, not architecture.
            cv.rect(wx0, wy0 + wh // 3, wx1, wy1, darken(dark_win))
        # sash bar two-thirds up, plus one vertical muntin
        cv.hline(wx0, wx1, wy0 + wh // 3, trim)
        cv.vline((wx0 + wx1) // 2, wy0, wy1, trim)
        cv.hline(wx0 - 2, wx1 + 2, wy1 + 2, trim)          # stone sill
        if on:                                             # warm spill on sill
            cv.hline(wx0 - 1, wx1 + 1, wy1 + 2, (170, 85, 0))


def _ghost_sign(cv, text, cx, y, wall, phase):
    """Faded painted advertisement — half-coverage dither in a lighter tone
    of the wall itself, so it sits *in* the brick instead of on top of it."""
    c = lighten(wall) if phase == 'day' else lighten(wall)
    tmp = Canvas()
    font.draw_centered(tmp, text, cx, y, (255, 255, 255))
    src = tmp.im.load()
    for yy in range(y, min(H, y + 5)):
        for xx in range(max(0, cx - 30), min(W, cx + 31)):
            if src[xx, yy] != (0, 0, 0) and dither(xx, yy, 2):
                cv.put(xx, yy, c)


def _awning(cv, x0, x1, y0, y1, colours, phase):
    """Striped canvas awning. It overhangs the facade by a pixel or two and
    ends in a scalloped valance — the overhang is what reads as depth on a
    face that is otherwise perfectly flat."""
    a1, a2 = colours
    if phase == 'night':
        a1, a2 = darken(a1), darken(a2)
    depth = y1 - y0
    for k in range(depth + 1):
        over = k // 3                                      # slopes outward
        y = y0 + k
        for x in range(x0 + 1 - over, x1 + over):
            cv.put(x, y, a1 if ((x - x0) // 4) % 2 == 0 else a2)
    over = depth // 3
    for x in range(x0 + 1 - over, x1 + over):              # scalloped hem
        if (x - x0) % 8 in (3, 4, 5):
            cv.put(x, y1 + 1, darken(a2))
        cv.put(x, y0, darken(a1))                          # shadow line on top


def _shopfront(cv, x0, x1, ground_y, wall, trim, dark_win, lit, phase):
    y0, y1 = ground_y - DISP_TOP, ground_y - BULK_H - 1
    cv.rect(x0 + 1, y0 - 1, x1 - 1, ground_y, trim)
    win = LIT_WIN if lit else dark_win

    door_w = 8
    dx = x1 - 4 - door_w                                   # door to the right
    # display window, mullioned
    cv.rect(x0 + 3, y0, dx - 3, y1, win)
    for mx in range(x0 + 3 + 9, dx - 3, 9):
        cv.vline(mx, y0, y1, trim)
    cv.frame(x0 + 2, y0 - 1, dx - 2, y1 + 1, darken(trim))
    if lit:                                                # warm spill outward
        cv.hline(x0 + 2, dx - 2, y1 + 2, (170, 85, 0))

    # door: glass upper, panel lower, knob
    cv.rect(dx, y0, dx + door_w, ground_y - 1, trim)
    cv.rect(dx + 1, y0 + 1, dx + door_w - 1, y0 + 11, win)
    cv.hline(dx + 1, dx + door_w - 1, y0 + 5, trim)
    cv.put(dx + door_w - 2, y0 + 15, (255, 255, 85))

    # bulkhead below the glass
    cv.rect(x0 + 2, ground_y - BULK_H, x1 - 2, ground_y - 1, darken(wall))
    cv.hline(x0 + 2, x1 - 2, ground_y - BULK_H, trim)


def _blade_sign(cv, x, y, spec, phase):
    """A small sign on a bracket, sticking out perpendicular from the wall."""
    bg, fg = spec
    if phase == 'night':
        fg = (255, 255, 85)
    cv.hline(x, x + 2, y - 2, BLACK)                       # bracket
    cv.rect(x + 2, y - 1, x + 12, y + 9, bg)
    cv.frame(x + 2, y - 1, x + 12, y + 9, BLACK)
    for k in range(1, 9, 2):                               # abstract lettering
        cv.hline(x + 4, x + 10, y + k, fg)


# ============================================================================
# STREET FURNITURE
# ============================================================================

def lamppost(cv, x, ground_y, phase, h=34, on=None):
    """The scrolled crossbar is what makes this read as cast iron rather than
    as an antenna — but below about 26px tall the arms land level with the
    globe and the whole thing turns into a crucifix, so short posts drop it."""
    on = phase in ('dusk', 'night') if on is None else on
    top_y = ground_y - h
    cv.vline(x, top_y, ground_y, BLACK)
    cv.hline(x - 2, x + 2, ground_y, BLACK)
    cv.hline(x - 3, x + 3, ground_y - 1, BLACK)
    if h >= 26:
        cv.hline(x - 4, x + 4, top_y + 7, BLACK)
        cv.put(x - 5, top_y + 8, BLACK)
        cv.put(x + 5, top_y + 8, BLACK)
    cv.rect(x - 1, top_y, x + 1, top_y + 2, BLACK)         # lantern housing
    cv.disc(x, top_y - 2, 2, (255, 255, 170) if on else (170, 170, 170))
    cv.put(x, top_y - 5, BLACK)                            # finial
    if on:
        for dy in range(-7, 8):
            for dx in range(-7, 8):
                d = dx * dx + dy * dy
                if 6 < d <= 42 and dither(x + dx, top_y + dy, 1):
                    cv.put(x + dx, top_y - 2 + dy, (255, 255, 85))


def leafy_tree(cv, x, ground_y, phase, h=30, r=9):
    dark, light = TREE[phase]
    trunk = (85, 85, 0) if phase == 'day' else BLACK
    cy = ground_y - h + r
    cv.vline(x, cy, ground_y, trunk)
    cv.vline(x + 1, cy + 4, ground_y, trunk)
    cv.disc(x, cy - 1, r, dark)
    for dy in range(-r, 1):                                # lit crown
        hw = int(math.sqrt(max(0, r * r - dy * dy)))
        for dx in range(-hw + 1, hw - 1):
            if noise(x + dx, dy, 7) > 0.5:
                cv.put(x + dx, cy - 1 + dy, light)
    for dx in range(-r, r + 1):                            # crown silhouette
        hw = int(math.sqrt(max(0, r * r - dx * dx)))
        cv.put(x + dx, cy - 1 - hw, BLACK)


def parked_car(cv, x, ground_y, phase, body=(170, 0, 0), facing='left'):
    dark = darken(body)
    glass = (85, 170, 255) if phase == 'day' else (0, 85, 170)
    cv.rect(x + 4, ground_y - 12, x + 19, ground_y - 8, dark)   # cabin
    cv.rect(x, ground_y - 8, x + 23, ground_y - 3, body)        # body
    cv.hline(x, x + 23, ground_y - 8, dark)
    cv.rect(x + 5, ground_y - 11, x + 10, ground_y - 9, glass)
    cv.rect(x + 12, ground_y - 11, x + 18, ground_y - 9, glass)
    cv.disc(x + 5, ground_y - 2, 2, BLACK)
    cv.disc(x + 18, ground_y - 2, 2, BLACK)
    cv.put(x + 5, ground_y - 2, (170, 170, 170))
    cv.put(x + 18, ground_y - 2, (170, 170, 170))
    hl = (255, 255, 170) if phase != 'day' else (255, 255, 85)
    nose, tail = (x, x + 23) if facing == 'left' else (x + 23, x)
    cv.put(nose, ground_y - 6, hl)
    cv.put(nose, ground_y - 5, hl)
    cv.put(tail, ground_y - 6, (255, 0, 0))


def hydrant(cv, x, ground_y, phase):
    c = (255, 85, 85) if phase != 'night' else (170, 0, 0)
    cv.rect(x, ground_y - 6, x + 3, ground_y - 1, c)
    cv.put(x - 1, ground_y - 4, c)
    cv.put(x + 4, ground_y - 4, c)
    cv.hline(x + 1, x + 2, ground_y - 7, c)


def mailbox(cv, x, ground_y, phase):
    c = (0, 85, 170) if phase == 'day' else (0, 0, 85)
    cv.rect(x, ground_y - 9, x + 8, ground_y - 3, c)
    for k in range(3):
        cv.hline(x + k, x + 8 - k, ground_y - 10 - k, c)
    cv.vline(x + 2, ground_y - 3, ground_y, BLACK)
    cv.vline(x + 6, ground_y - 3, ground_y, BLACK)


def bench(cv, x, ground_y, phase):
    c = (85, 85, 0) if phase == 'day' else BLACK
    cv.hline(x, x + 14, ground_y - 1, c)
    cv.hline(x, x + 14, ground_y - 2, c)
    cv.vline(x + 1, ground_y - 1, ground_y + 2, c)
    cv.vline(x + 13, ground_y - 1, ground_y + 2, c)
    cv.hline(x + 1, x + 13, ground_y - 6, c)
    cv.vline(x + 2, ground_y - 6, ground_y - 2, c)
    cv.vline(x + 12, ground_y - 6, ground_y - 2, c)


def water_tower(cv, x, base_y, phase):
    body = {'day': (170, 170, 170), 'dusk': (255, 170, 85),
            'night': (85, 85, 170)}[phase]
    leg = (85, 85, 85) if phase == 'day' else BLACK
    cv.rect(x - 8, base_y - 22, x + 8, base_y - 14, body)
    cv.hline(x - 8, x + 8, base_y - 22, leg)
    for k in range(4):
        cv.hline(x - 8 + k, x + 8 - k, base_y - 14 + k, body)
    cv.hline(x - 1, x, base_y - 25, body)
    for dx in (-6, -2, 2, 6):
        cv.vline(x + dx, base_y - 11, base_y, leg)
    cv.hline(x - 7, x + 7, base_y - 6, leg)


def steeple(cv, x, base_y, phase):
    body = {'day': (170, 170, 170), 'dusk': (255, 170, 85),
            'night': (85, 85, 170)}[phase]
    cv.rect(x, base_y - 16, x + 7, base_y, body)
    for k in range(11):
        hw = max(0, 3 - k // 4)
        cv.hline(x + 3 - hw, x + 3 + hw, base_y - 17 - k, body)
    cv.vline(x + 3, base_y - 32, base_y - 29, body)
    cv.hline(x + 2, x + 4, base_y - 31, body)


def treeline(cv, base_y, phase, amp=6, seed=3):
    """A wooded ridge behind the town — keeps the roofline from butting
    straight into empty sky."""
    dark, light = TREE[phase]
    ridge = {'day': (0, 85, 0), 'dusk': (0, 85, 85),
             'night': (0, 0, 85)}[phase]
    for x in range(W):
        t = base_y - amp * (0.6 + 0.4 * math.sin(x * 0.05 + seed))
        t -= noise(x // 3, seed, 2) * 4
        cv.vline(x, int(t), base_y, ridge)
        if noise(x, seed, 5) > 0.72:
            cv.put(x, int(t), dark)


# ============================================================================
# SCENE A — MAIN STREET
# ============================================================================

ROW = [
    # x0, x1, colour,       roof, name,       sign bg/fg,                  awning,                          lit,     cornice,  ghost
    (  0,  42, 'cream',      110, 'BAKERY',   ((85, 0, 0), (255, 255, 170)),   ((255, 85, 85), (255, 255, 255)), (0,),   'dentil',  None),
    ( 42,  84, 'brick_red',   96, 'HARDWARE', ((0, 0, 85), (255, 255, 255)),   None,                            (1,),   'stepped', 'FEED'),
    ( 84, 122, 'sage',       114, 'CAFE',     ((255, 255, 170), (0, 85, 0)),   ((0, 170, 85), (255, 255, 255)), (0, 1), 'flat',    None),
    (122, 158, 'tan',        102, 'BOOKS',    ((85, 0, 85), (255, 255, 170)),  None,                            (),     'peak',    None),
    (158, 199, 'clapboard',  108, 'MARKET',   ((255, 170, 0), (85, 0, 0)),     ((0, 85, 170), (255, 255, 255)), (1,),   'dentil',  None),
]



# ============================================================================
# NIGHT LIGHTING
# ============================================================================
#
# A binary "dark outside = every window on" is what the first build did, and it
# means Main Street blazes just as brightly at 03:00 as at 20:00. A real small
# town is dark by midnight. Two independent things are modelled, because they
# answer different questions:
#
#   DISPLAY GLASS  = is the shop OPEN?     wall-clock trading hours
#   UPPER WINDOWS  = is anyone HOME?       flats above the shops, own curve
#
# Both are only drawn once it is actually dark, which comes from the real sun,
# so the lit hours shorten in summer and stretch in winter on their own.
#
# Trading hours are wall-clock on purpose. A cafe opens at six because that is
# when cafes open, not because it is 50 minutes before sunrise — and in
# December that distinction is over an hour.

def _hm(h, m=0):
    return h * 60 + m

# shop -> (opens, closes)
SHOP_HOURS = {
    'BAKERY':   (_hm(4, 30), _hm(17, 0)),   # bakers start in the dark
    'CAFE':     (_hm(6, 0),  _hm(21, 0)),   # open at six, the other early one
    'MARKET':   (_hm(7, 0),  _hm(21, 0)),
    'HARDWARE': (_hm(8, 0),  _hm(18, 0)),
    'BOOKS':    (_hm(10, 0), _hm(18, 0)),
}

# shop -> {upper window index: the minute it goes dark}
# Staggered on purpose: a row that goes dark all at once reads as a power cut.
# One window — the flat over the cafe — burns until 03:00 so the small hours
# are not completely dead.
APARTMENTS = {
    'BAKERY':   {0: _hm(21, 30)},           # up at four, so asleep early
    'CAFE':     {0: _hm(22, 30), 1: _hm(3, 0)},
    'HARDWARE': {1: _hm(23, 0)},
    'MARKET':   {1: _hm(23, 30)},
    'BOOKS':    {},
}


# Two separate questions. "Is the sun down?" governs the lamps and the flats;
# dusk counts, which is the point — a bare sunrise..sunset window left the whole
# half-hour of dusk ramp unlit and then snapped the entire street on at once.
# "Do you need the light on?" also covers a wet afternoon, and governs the
# display glass. Mirrors is_dark_now()/lights_wanted() in main.c.
def is_dark(phase):
    return phase != 'day'


# Rain, snow, storm and heavy overcast all draw the same grey sky, and a shop
# trading under it with dark windows reads as shut rather than as open.
GLOOMY = ('cloudy', 'rain', 'snow', 'storm')


def is_gloomy(weather):
    return weather in GLOOMY


def lights_wanted(phase, weather):
    return phase != 'day' or is_gloomy(weather)


def shop_is_open(name, cur_min):
    hours = SHOP_HOURS.get(name)
    if not hours:
        return False
    o, c = hours
    return o <= cur_min < c


def apartment_mask(name, cur_min, sunset):
    """Which upper windows are lit. A flat is lit from sunset until its own
    off-minute, wrapping past midnight — which is why this uses a window test
    rather than a plain comparison."""
    mask = []
    for idx, off in APARTMENTS.get(name, {}).items():
        span = (off - sunset) % 1440
        if (cur_min - sunset) % 1440 <= span:
            mask.append(idx)
    return tuple(mask)


# Promoted to module level so the holiday mock-ups can layer dressing over the
# same row without re-deriving where the sidewalk is.
GROUND_Y, STREET_Y = 194, 206


def scene_main_street(cv, phase, cars=3, cur_min=None,
                      sunrise=412, sunset=1214, weather='clear'):
    draw_sky(cv, phase, 96)
    celestial(cv, phase, day=(28, 40), dusk=(174, 78), night=(174, 40))
    if phase != 'night':
        draw_clouds(cv, 58, phase, 3)

    treeline(cv, 118, phase)
    steeple(cv, 46, 112, phase)
    water_tower(cv, 168, 114, phase)

    cv.rect(0, GROUND_Y, W - 1, STREET_Y - 1, SIDEWALK[phase])
    cv.hline(0, W - 1, STREET_Y - 1, CURB[phase])
    cv.rect(0, STREET_Y, W - 1, H - 1, STREET[phase])
    for x in range(24, W, 34):
        cv.vline(x, GROUND_Y + 1, STREET_Y - 2, CURB[phase])   # slab joints
    for x in range(2, W, 16):
        cv.hline(x, x + 7, 218, LANE[phase])                   # centre line

    for (x0, x1, col, roof, name, sign, awn, lit, corn, ghost) in ROW:
        if cur_min is None:
            # Legacy behaviour for the scene and holiday sheets: dark outside
            # means the table's lit windows are on.
            apt = lit if phase != 'day' else ()
            shop = bool(lit) and phase != 'day'
        else:
            # The flats keep to the sun — nobody switches the bedroom light on
            # because it is raining — while the display glass follows the light
            # level. apartment_mask() is anchored on sunset and returns nothing
            # in the middle of the day by its own arithmetic, so the two stay
            # independent even though `dark` now includes dusk.
            dark = is_dark(phase)
            apt = apartment_mask(name, cur_min, sunset) if dark else ()
            shop = lights_wanted(phase, weather) and shop_is_open(name, cur_min)
        storefront(cv, x0, x1, roof, GROUND_Y, phase, colour=col, name=name,
                   sign=sign, awning=awn, lit=apt, cornice=corn, ghost=ghost,
                   shop_lit=shop)

    # Street furniture and signage compete for the same 30px band, and the
    # signage wins: full-height lampposts put their globes squarely on the
    # sign boards. The posts stand on the seams *between* storefronts, where
    # the only thing at globe height is two sign frames meeting; the trees
    # are short enough that their crowns clear the boards entirely.
    # Municipal lamps are on a photocell, not a light meter: dusk to dawn, plus
    # a midday thunderstorm, the one daytime sky dark enough to trip one. Rain
    # and overcast are not — streetlights burning over a merely grey afternoon
    # is the tell of a face with no daylight state at all.
    lamps_on = phase != 'day' or weather == 'storm'
    lamppost(cv, 42, GROUND_Y - 1, phase, h=38, on=lamps_on)
    lamppost(cv, 122, GROUND_Y - 1, phase, h=38, on=lamps_on)
    lamppost(cv, 192, GROUND_Y - 1, phase, h=30, on=lamps_on)
    leafy_tree(cv, 66, GROUND_Y - 1, phase, h=28, r=8)
    leafy_tree(cv, 142, GROUND_Y - 1, phase, h=26, r=8)
    hydrant(cv, 100, GROUND_Y - 1, phase)
    mailbox(cv, 172, GROUND_Y - 1, phase)

    # `cars` is how many stay parked. Traffic and parked cars compete for the
    # same 12px band — the sunrise/sunset row occupies the rest of the road —
    # so a drive-by scene has to give some of the kerb back.
    parked = [(30, (170, 0, 0)), (96, (0, 85, 170)), (162, (255, 255, 255))]
    for x, body in parked[:cars]:
        parked_car(cv, x, STREET_Y + 2, phase, body=body, facing='left')


# ============================================================================
# SCENE B — COURTHOUSE SQUARE
# ============================================================================
#
# Two things the first pass got badly wrong here.
#
#   * The pediment was 104px wide and 12px tall. At that pitch a Greek Revival
#     gable stops reading as a roof and reads as a pair of wings — the whole
#     courthouse looked like an aeroplane. It wants a base no wider than about
#     70% of the block and a rise of at least 0.65 of its half-width.
#   * The portico was drawn as dark columns on a light wall, which is exactly
#     inverted and comes out as prison bars. A portico is sunlit stone columns
#     standing in front of a wall in deep shadow: paint the recess dark first,
#     then the columns in the light body tone.
#
# The tower is deliberately stubby. The obvious design is a tall spire, but
# the digital clock owns y=18..64 dead centre, and a spire either vanishes
# behind it or forces the dial down into the pediment. Capping at y=58 works
# because that band is where the colon of the clock sits, which is mostly
# empty — and a squat cupola is the honest silhouette for a county
# courthouse anyway.

CH_X0, CH_X1 = 44, 156
CH_ROOF, CH_APEX = 126, 100
CH_GROUND, LAWN_Y = 182, 190


def scene_courthouse(cv, phase):
    draw_sky(cv, phase, 112)
    celestial(cv, phase, day=(26, 40), dusk=(26, 92), night=(176, 42))
    if phase != 'night':
        draw_clouds(cv, 54, phase, 2)

    treeline(cv, 132, phase, amp=5, seed=6)

    for (x0, x1, col, name, sign, awn, lit) in [
        (0, 44, 'clapboard', 'POST', ((0, 85, 170), (255, 255, 255)), None, (0,)),
        (156, 199, 'brick_red', 'BANK', ((255, 255, 170), (85, 0, 0)),
         ((85, 85, 0), (255, 255, 170)), (1,)),
    ]:
        storefront(cv, x0, x1, 124, CH_GROUND, phase, colour=col, name=name,
                   sign=sign, awning=awn, lit=lit, cornice='dentil')

    body = wall_of('ivory', phase)
    trim = darken(body)
    shade = darken(body, 2)
    rim = RIM[phase]
    mid = (CH_X0 + CH_X1) // 2

    _tower(cv, 88, 112, 58, CH_ROOF, body, trim, rim, phase)

    # ---- main block -------------------------------------------------------
    cv.rect(CH_X0, CH_ROOF, CH_X1, CH_GROUND, body)
    cv.vline(CH_X0, CH_ROOF, CH_GROUND, rim)
    cv.vline(CH_X1, CH_ROOF, CH_GROUND, rim)

    # ---- portico: dark recess first, sunlit columns on top ----------------
    col_top, col_bot = CH_ROOF + 6, CH_GROUND - 20
    cv.rect(CH_X0 + 6, col_top - 2, CH_X1 - 6, col_bot + 2, shade)
    for cx in range(CH_X0 + 8, CH_X1 - 16, 18):
        cv.rect(cx, col_top, cx + 8, col_bot, body)
        cv.vline(cx, col_top, col_bot, trim)               # shaded flute
        cv.vline(cx + 7, col_top, col_bot, trim)
        cv.rect(cx - 1, col_top - 2, cx + 9, col_top, body)      # capital
        cv.rect(cx - 1, col_bot, cx + 9, col_bot + 2, body)      # base
        cv.put(cx - 1, col_top - 2, rim)
        cv.put(cx + 9, col_top - 2, rim)

    # entablature the columns carry
    cv.rect(CH_X0 - 2, CH_ROOF, CH_X1 + 2, CH_ROOF + 5, trim)
    cv.hline(CH_X0 - 2, CH_X1 + 2, CH_ROOF, rim)
    for x in range(CH_X0, CH_X1, 4):                       # dentil course
        cv.put(x, CH_ROOF + 4, rim)

    # ---- pediment ---------------------------------------------------------
    half = 38
    span = CH_ROOF - CH_APEX
    for k in range(span + 1):
        hw = int(half * k / span)
        cv.hline(mid - hw, mid + hw, CH_APEX + k, body)
        cv.put(mid - hw, CH_APEX + k, rim)
        cv.put(mid + hw, CH_APEX + k, rim)
    cv.hline(mid - half, mid + half, CH_ROOF, rim)
    _dial_ring(cv, mid, CH_ROOF - 9, 4, trim, rim,         # tympanum bullseye
               LIT_WIN if phase != 'day' else DARK_WIN[phase])

    # ---- entrance storey and steps ---------------------------------------
    cv.rect(CH_X0 + 3, col_bot + 3, CH_X1 - 3, CH_GROUND, trim)
    for dx in (mid - 30, mid - 8, mid + 14):
        cv.rect(dx, CH_GROUND - 16, dx + 14, CH_GROUND, shade)
        for k in range(4):                                 # arched head
            hw = 7 - k
            cv.hline(dx + 7 - hw, dx + 7 + hw, CH_GROUND - 19 + k, shade)
        if phase != 'day':
            cv.rect(dx + 2, CH_GROUND - 15, dx + 12, CH_GROUND - 9, LIT_WIN)
    for k in range(LAWN_Y - CH_GROUND):
        cv.hline(CH_X0 - 4 - k * 3, CH_X1 + 4 + k * 3, CH_GROUND + k,
                 body if k % 2 == 0 else trim)

    # ---- park foreground --------------------------------------------------
    cv.rect(0, LAWN_Y, W - 1, H - 1, GRASS[phase])
    for x in range(W):
        for y in range(LAWN_Y, H):
            if noise(x, y // 2, 4) > 0.80:
                cv.put(x, y, darken(GRASS[phase]))
    brick = FACADE['brick_red'][phase]
    for y in range(LAWN_Y, H):
        t = (y - LAWN_Y) / (H - LAWN_Y)
        hw = int(6 + 12 * t)
        cv.hline(mid - hw, mid + hw, y, brick if y % 3 else darken(brick))
        cv.put(mid - hw, y, RIM[phase])
        cv.put(mid + hw, y, RIM[phase])

    _gazebo(cv, 32, 208, phase)
    _memorial(cv, 172, 206, phase)
    bench(cv, 58, 202, phase)
    bench(cv, 126, 202, phase)
    lamppost(cv, 76, 200, phase, h=24)
    lamppost(cv, 124, 200, phase, h=24)
    leafy_tree(cv, 10, 198, phase, h=34, r=10)
    leafy_tree(cv, 192, 198, phase, h=32, r=10)


def _tower(cv, x0, x1, top_y, base_y, body, trim, rim, phase):
    cx = (x0 + x1) // 2
    cv.rect(x0, top_y, x1, base_y, body)
    cv.vline(x0, top_y, base_y, rim)
    cv.vline(x1, top_y, base_y, rim)

    # shallow dome + weathervane
    for k in range(7):
        hw = (x1 - x0) // 2 - k
        cv.hline(cx - hw, cx + hw, top_y + 6 - k, trim)
        cv.put(cx - hw, top_y + 6 - k, rim)
        cv.put(cx + hw, top_y + 6 - k, rim)
    cv.vline(cx, top_y - 6, top_y - 1, rim)
    cv.hline(cx - 3, cx + 3, top_y - 5, rim)
    cv.put(cx + 3, top_y - 6, rim)
    cv.rect(x0 - 2, top_y + 7, x1 + 2, top_y + 9, trim)        # cornice
    cv.hline(x0 - 2, x1 + 2, top_y + 7, rim)

    for k in range(4):                                          # belfry louvres
        cv.hline(cx - 7, cx + 7, top_y + 12 + k * 3, darken(trim))
    cv.frame(cx - 8, top_y + 11, cx + 8, top_y + 22, rim)

    _dial(cv, cx, 89, 9, rim, phase)


def _dial_ring(cv, cx, cy, r, trim, rim, fill):
    cv.disc(cx, cy, r, fill)
    for a in range(0, 360, 20):
        rad = math.radians(a)
        cv.put(round(cx + math.cos(rad) * r), round(cy + math.sin(rad) * r), trim)


def _dial(cv, cx, cy, r, rim, phase, hour=10, minute=24):
    """The courthouse clock, set to the same time the digital chrome shows —
    a dial reading a different time than the watch is the sort of thing that
    is invisible in a mock-up and maddening on the wrist."""
    face = WHITE if phase != 'night' else (255, 255, 170)
    cv.disc(cx, cy, r + 1, rim)
    cv.disc(cx, cy, r, face)
    for a in range(0, 360, 30):
        rad = math.radians(a - 90)
        t0 = r - 3 if a % 90 == 0 else r - 2
        for t in range(t0, r):
            cv.put(round(cx + math.cos(rad) * t), round(cy + math.sin(rad) * t), rim)
    ha = math.radians(((hour % 12) + minute / 60) * 30 - 90)
    ma = math.radians(minute * 6 - 90)
    for t in range(1, r - 5):
        cv.put(round(cx + math.cos(ha) * t), round(cy + math.sin(ha) * t), rim)
    for t in range(1, r - 3):
        cv.put(round(cx + math.cos(ma) * t), round(cy + math.sin(ma) * t), rim)
    cv.put(cx, cy, rim)
    if phase == 'night':                                       # backlit halo
        for dy in range(-r - 4, r + 5):
            for dx in range(-r - 4, r + 5):
                d = dx * dx + dy * dy
                if (r + 1) ** 2 < d <= (r + 4) ** 2 and dither(cx + dx, cy + dy, 1):
                    cv.put(cx + dx, cy + dy, (85, 85, 0))


def _gazebo(cv, x, ground_y, phase):
    """Bandstand on the lawn — open sides, so the interior has to be a shade
    darker than the roof or it collapses into a solid lump."""
    post = (85, 0, 0) if phase == 'day' else BLACK
    roofc = {'day': (170, 85, 0), 'dusk': (85, 0, 85), 'night': (0, 0, 85)}[phase]
    inner = {'day': (170, 170, 85), 'dusk': (85, 85, 0), 'night': (0, 0, 0)}[phase]
    cv.rect(x - 10, ground_y - 14, x + 10, ground_y - 1, inner)
    for dx in (-10, -6, 6, 10):
        cv.vline(x + dx, ground_y - 15, ground_y - 1, post)
    cv.hline(x - 10, x + 10, ground_y - 7, post)               # rail
    cv.rect(x - 12, ground_y - 1, x + 12, ground_y + 1, post)  # deck
    for k in range(7):                                         # conical roof
        hw = 13 - 2 * k
        cv.hline(x - hw, x + hw, ground_y - 15 - k, roofc)
        cv.put(x - hw, ground_y - 15 - k, BLACK)
        cv.put(x + hw, ground_y - 15 - k, BLACK)
    cv.vline(x, ground_y - 25, ground_y - 22, post)            # finial
    if phase != 'day':
        cv.put(x - 3, ground_y - 11, LIT_WIN)
        cv.put(x + 3, ground_y - 11, LIT_WIN)


def _memorial(cv, x, ground_y, phase):
    """War memorial obelisk on a stepped plinth. Without the plinth it is a
    1px stick and reads as a stray scratch on the lawn."""
    c = {'day': (170, 170, 170), 'dusk': (170, 85, 85), 'night': (85, 85, 85)}[phase]
    cv.rect(x - 2, ground_y - 22, x + 2, ground_y - 7, c)
    cv.vline(x - 2, ground_y - 22, ground_y - 7, darken(c))
    for k in range(3):
        cv.hline(x - 2 + k, x + 2 - k, ground_y - 25 + k, c)
    cv.rect(x - 4, ground_y - 7, x + 4, ground_y - 4, c)
    cv.rect(x - 6, ground_y - 4, x + 6, ground_y - 2, darken(c))
    cv.rect(x - 8, ground_y - 2, x + 8, ground_y, darken(c))


# ============================================================================
# SCENE C — DOWN THE STREET (one-point perspective)
# ============================================================================
#
# The other two candidates are flat elevations. This one is the reason to run
# a comparison at all: same town, but standing in the middle of Main looking
# down it. Everything projects from a single vanishing point, so a fixed
# fraction of a wall's height is still a straight line on screen — which is
# what lets cornice, sign band and awning be drawn as simple interpolations.

VPX, VPY = 92, 126           # vanishing point, set below the digital clock
NEAR_Y = 240                 # the ground plane where t = 1
BLDG_DX = 200                # building line, horizontal offset from the VP
CURB_DX = 150                # kerb line, ditto

# Separate station lists per side. With one shared list and the VP at x=100
# the two rows came out as an exact mirror of each other, which no street has
# ever looked like — the giveaway was that every cornice met its opposite
# number at precisely the same height.
STATIONS_L = (0.66, 0.48, 0.36, 0.275, 0.21, 0.165, 0.13)
STATIONS_R = (0.58, 0.44, 0.33, 0.255, 0.20, 0.16, 0.128)


def _px(side, t):
    return VPX + side * BLDG_DX * t


def _curb_x(side, t):
    return VPX + side * CURB_DX * t


def _base_y(t):
    return VPY + (NEAR_Y - VPY) * t


def _top_y(t, tn):
    """`tn` is the roofline in the near plane, so a smaller value is a taller
    building. Varying it per building is what steps the cornice line; a single
    global value drew both rooflines as one straight run into the vanishing
    point, and the street read as a corridor rather than a block."""
    return VPY + (tn - VPY) * t


#   colour,       name,     sign bg/fg,                      awning,                          lit,  top-near
BLOCK_L = [
    ('brick_red', 'GRILL',  ((85, 0, 0), (255, 255, 170)),   ((255, 85, 85), (255, 255, 255)), True,  18),
    ('cream',     'DRUG',   ((0, 85, 170), (255, 255, 255)), None,                             True,  40),
    ('sage',      'BARBER', ((255, 255, 170), (0, 85, 0)),   ((0, 170, 85), (255, 255, 255)), False,  26),
    ('tan',       'HOTEL',  ((85, 0, 85), (255, 255, 170)),  None,                             True,   8),
    ('brick_dark', 'SHOE',  ((0, 0, 85), (255, 255, 255)),   None,                             True,  34),
    ('clapboard', 'FEED',   ((255, 170, 0), (85, 0, 0)),     None,                            False,  44),
]
BLOCK_R = [
    ('clapboard', 'HOTEL',  ((255, 170, 0), (85, 0, 0)),     None,                             True,  12),
    ('sage',      'CAFE',   ((255, 255, 170), (0, 85, 0)),   ((0, 170, 85), (255, 255, 255)), True,  36),
    ('brick_red', 'FEED',   ((85, 0, 0), (255, 255, 170)),   None,                            False,  22),
    ('cream',     'DRUG',   ((0, 85, 170), (255, 255, 255)), ((255, 85, 85), (255, 255, 255)), True,  42),
    ('tan',       'BANK',   ((85, 0, 85), (255, 255, 170)),  None,                            False,  16),
    ('brick_dark', 'SHOE',  ((0, 0, 85), (255, 255, 255)),   None,                             True,  38),
]


def scene_down_street(cv, phase):
    draw_sky(cv, phase, VPY)
    celestial(cv, phase, day=(30, 44), dusk=(92, 92), night=(170, 40))
    if phase != 'night':
        draw_clouds(cv, 56, phase, 3)

    # The town ends in a wooded ridge with the courthouse cupola in front of
    # it — Main Street needs something to vanish *into*, or the eye runs off
    # the end of the road and out of the frame.
    ridge = {'day': (0, 85, 0), 'dusk': (0, 85, 85), 'night': (0, 0, 85)}[phase]
    for x in range(W):
        t = VPY - 12 - 6 * math.sin(x * 0.04 + 1.2) - noise(x // 3, 1, 2) * 3
        cv.vline(x, int(t), VPY, ridge)
    _far_courthouse(cv, VPX, VPY, phase)

    # ---- ground plane -----------------------------------------------------
    cv.rect(0, VPY, W - 1, H - 1, STREET[phase])
    for side in (-1, 1):
        _sidewalk(cv, side, phase)
    _centre_line(cv, phase)

    # ---- buildings, far to near so the near ones occlude ------------------
    for side, stations, block in ((-1, STATIONS_L, BLOCK_L),
                                  (1, STATIONS_R, BLOCK_R)):
        for i in range(len(stations) - 2, -1, -1):
            _persp_building(cv, side, stations[i], stations[i + 1],
                            block[i % len(block)], phase)

    # ---- furniture, also far to near --------------------------------------
    # Only two faces down the street are wide enough to carry a legible sign,
    # and a lamppost planted through the middle of one turns DRUG into "UG".
    # These stations are chosen to land the posts on the blank faces between.
    for side, ts in ((-1, (0.175, 0.27, 0.40)), (1, (0.19, 0.30, 0.55))):
        for t in ts:
            _persp_lamp(cv, side, t, phase)
    for side, t, body in ((1, 0.28, (255, 255, 255)), (-1, 0.34, (0, 85, 170)),
                          (-1, 0.55, (170, 0, 0))):
        _persp_car(cv, side, t, phase, body)


def _far_courthouse(cv, cx, base_y, phase):
    """The same building as scene B, three hundred yards off — a callback,
    and a stop for the eye at the end of the street."""
    body = {'day': (170, 170, 170), 'dusk': (255, 170, 85),
            'night': (85, 85, 170)}[phase]
    rim = BLACK
    cv.rect(cx - 13, base_y - 16, cx + 13, base_y, body)
    cv.hline(cx - 14, cx + 14, base_y - 16, rim)
    for k in range(5):                                     # pediment
        hw = 8 - k
        cv.hline(cx - hw, cx + hw, base_y - 17 - k, body)
    cv.rect(cx - 4, base_y - 30, cx + 4, base_y - 21, body)   # tower
    cv.frame(cx - 4, base_y - 30, cx + 4, base_y - 21, rim)
    cv.put(cx, base_y - 26, rim)                              # the dial
    for k in range(3):
        cv.hline(cx - 3 + k, cx + 3 - k, base_y - 33 + k, body)
    if phase != 'day':
        cv.put(cx - 7, base_y - 8, LIT_WIN)
        cv.put(cx + 7, base_y - 8, LIT_WIN)


def _sidewalk(cv, side, phase):
    """Between the building line and the kerb — both straight lines through
    the vanishing point, so for any column the band is a simple interpolation.
    Columns where the band lands above the horizon are behind the viewer."""
    c, curb = SIDEWALK[phase], CURB[phase]
    xb, xc = _px(side, 1.0), _curb_x(side, 1.0)
    for x in range(W):
        yb = VPY + (x - VPX) * (NEAR_Y - VPY) / (xb - VPX)
        yc = VPY + (x - VPX) * (NEAR_Y - VPY) / (xc - VPX)
        if yb <= VPY or yc <= VPY:
            continue
        y0, y1 = sorted((yb, yc))
        cv.vline(x, y0, y1, c)
        cv.vline(x, y1, y1 + 1, curb)


def _centre_line(cv, phase):
    """Dashes marching to the vanishing point, spaced geometrically so they
    crowd together with distance the way real ones do."""
    t = 0.95
    while t > 0.12:
        y0, y1 = _base_y(t), _base_y(t * 0.86)
        x = VPX
        half = max(0, int(3 * t))
        cv.rect(x - half, y1, x + half, y0, LANE[phase])
        t *= 0.72


def _persp_building(cv, side, t0, t1, spec, phase):
    colour, name, sign, awning, lit, tn = spec
    wall = wall_of(colour, phase)
    trim = darken(wall)
    rim = RIM[phase]
    lit = lit and phase != 'day'

    x0, x1 = _px(side, t0), _px(side, t1)
    yt0, yt1 = _top_y(t0, tn), _top_y(t1, tn)
    yb0, yb1 = _base_y(t0), _base_y(t1)
    lo, hi = (int(min(x0, x1)), int(max(x0, x1)))

    def edge(x):
        u = (x - x0) / (x1 - x0) if x1 != x0 else 0.0
        return yt0 + (yt1 - yt0) * u, yb0 + (yb1 - yb0) * u

    for x in range(max(0, lo), min(W, hi + 1)):
        yt, yb = edge(x)
        h = yb - yt
        cv.vline(x, yt, yb, wall)
        cv.vline(x, yt, yt + h * 0.05, ROOF[phase])            # cornice
        cv.put(x, yt, rim)
        cv.vline(x, yt + h * 0.50, yt + h * 0.53, trim)        # belt course
        cv.vline(x, yb - h * 0.06, yb, darken(wall))           # bulkhead

    # A near wall is 130px tall, and one window band across it is a 34px sheet
    # of glass — a curtain wall, not a storefront. Tall walls get two storeys.
    tall = (yb0 - yt0) > 70
    rows = ((0.12, 0.26), (0.31, 0.45)) if tall else ((0.16, 0.42),)

    # Window bays step geometrically in t, not evenly in x — spacing them
    # evenly across the face is the tell that a "perspective" scene is really
    # a sheared rectangle.
    bays = 4
    for i in range(bays):
        ta = t0 * (t1 / t0) ** (i / bays)
        tb = t0 * (t1 / t0) ** ((i + 0.72) / bays)
        xa, xb = _px(side, ta), _px(side, tb)
        blo, bhi = int(min(xa, xb)), int(max(xa, xb))
        if bhi - blo < 1:
            continue
        for x in range(max(0, blo), min(W, bhi + 1)):
            yt, yb = edge(x)
            h = yb - yt
            for j, (a, b) in enumerate(rows):
                on = lit and (i + j) % 2 == 0
                cv.vline(x, yt + h * a, yt + h * b,
                         LIT_WIN if on else DARK_WIN[phase])
            cv.vline(x, yt + h * 0.70, yt + h * 0.92,
                     LIT_WIN if lit else DARK_WIN[phase])      # display glass

    # sign board across the middle band, with the name if it still fits
    if sign is not None and hi - lo >= 14:
        bg, fg = sign
        if phase == 'night':
            bg = darken(bg)
        for x in range(max(0, lo + 1), min(W, hi)):
            yt, yb = edge(x)
            h = yb - yt
            cv.vline(x, yt + h * 0.55, yt + h * 0.66, bg)
        # Centre the name on the *visible* part of the face. Centring on the
        # true face and letting the frame clip it turned HOTEL into "HOTG" on
        # the nearest building, which is worse than no sign at all.
        vlo, vhi = max(0, lo + 2), min(W - 1, hi - 2)
        if vhi - vlo >= font.width(name) + 2:
            yt, yb = edge((vlo + vhi) // 2)
            h = yb - yt
            font.draw_centered(cv, name, (vlo + vhi) // 2,
                               int(yt + h * 0.57), fg, shadow=darken(bg))

    if awning is not None and hi - lo >= 10:
        a1, a2 = awning
        if phase == 'night':
            a1, a2 = darken(a1), darken(a2)
        for x in range(max(0, lo + 1), min(W, hi)):
            yt, yb = edge(x)
            h = yb - yt
            cv.vline(x, yt + h * 0.66, yt + h * 0.70,
                     a1 if ((x - lo) // 3) % 2 == 0 else a2)

    # near vertical edge — the corner that separates this building from its
    # neighbour, and the only thing giving the row any solidity
    x_near = int(x0)
    if 0 <= x_near < W:
        cv.vline(x_near, yt0, yb0, rim)
    if lit:                                                    # light on pavement
        for x in range(max(0, lo), min(W, hi + 1)):
            _, yb = edge(x)
            if dither(x, int(yb) + 1, 2):
                cv.put(x, int(yb) + 1, (170, 85, 0))


def _persp_lamp(cv, side, t, phase):
    on = phase in ('dusk', 'night')
    x = int((_px(side, t) + _curb_x(side, t)) / 2)
    yb = _base_y(t)
    h = max(8, int(78 * t))
    yt = int(yb - h)
    cv.vline(x, yt, yb, BLACK)
    cv.hline(x - 1, x + 1, yb, BLACK)
    if h >= 24:                                # arms only when there is room
        cv.hline(x - 3, x + 3, yt + 6, BLACK)
    r = max(1, int(9 * t))
    cv.disc(x, yt - r, r, (255, 255, 170) if on else (170, 170, 170))
    if on:
        g = r * 3
        for dy in range(-g, g + 1):
            for dx in range(-g, g + 1):
                d = dx * dx + dy * dy
                if r * r < d <= g * g and dither(x + dx, yt + dy, 1):
                    cv.put(x + dx, yt - r + dy, (255, 255, 85))


def _persp_car(cv, side, t, phase, body):
    """A car at the kerb, scaled by depth. Below about 14px of length there is
    no room for a cabin, glass and wheels, and it degenerates into a coloured
    bar — better to leave that stretch of kerb empty."""
    L = int(52 * t)
    if L < 14:
        return
    x = int(_curb_x(side, t)) - (L if side > 0 else 0)
    y = int(_base_y(t))
    hb = max(3, L // 4)                        # body height
    hc = max(2, L // 6)                        # cabin height above the body
    wr = max(1, L // 10)                       # wheel radius
    glass = (85, 170, 255) if phase == 'day' else (0, 85, 170)

    cv.rect(x + L // 6, y - hb - hc, x + L - L // 5, y - hb, darken(body))
    cv.rect(x + L // 6 + 1, y - hb - hc + 1, x + L - L // 5 - 1, y - hb - 1, glass)
    cv.rect(x, y - hb, x + L, y - wr, body)
    cv.hline(x, x + L, y - hb, darken(body))
    cv.disc(x + L // 5, y - wr, wr, BLACK)
    cv.disc(x + L - L // 5, y - wr, wr, BLACK)
    if wr >= 2:
        cv.put(x + L // 5, y - wr, (170, 170, 170))
        cv.put(x + L - L // 5, y - wr, (170, 170, 170))
    nose, tail = (x, x + L) if side < 0 else (x + L, x)
    if phase != 'day':
        cv.put(nose, y - hb + 1, (255, 255, 170))
        cv.put(tail, y - hb + 1, (255, 0, 0))


SCENES = {
    'A_main_street':  scene_main_street,
    'B_courthouse':   scene_courthouse,
    'C_down_street':  scene_down_street,
}

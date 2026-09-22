"""Candidate traffic for Pixel Town — vehicles that drive down Main Street.

    python3 render_vehicles.py     # -> shots_vehicles/*.png

This is the street-level answer to Pixel City's fly-bys: every so often
something crosses the frame. Aircraft over a small town were declined, and
rightly — but a car going past the shops is what Main Street actually does.

Sprites are stored the way the fly-bys are, as rows of characters with one
character per pixel, so porting to C is a transcription rather than a redraw.
Rows are padded automatically, so the art can be ragged in the source.

    Legend — fixed
      .  transparent      K black          g dark grey     G light grey
      W  white            S chrome/silver  C glass
      R  red              r dark red       O orange        Y yellow
      B  blue             b dark blue      N green         n dark green
      T  tan

    Legend — recolourable
      A  body             a  body shadow

TRUCKS ARE SQUARE, CARS ARE LOW. Every box-bodied vehicle carries its body up
to the top row with flat vertical sides and no tapered corners, and the box
stands proud of the cab — that silhouette is what says "truck" at eleven pixels
tall. They were also shortened: the first pass drew them 26-28px long, and a
tall body on a long wheelbase still reads as a low slab. Cars keep their
tapered roofs and stay low, which is the whole contrast.

VARIANTS COME FROM RECOLOURING, NOT FROM MORE ART. A sedan drawn six times in
six colours is six times the flash for one silhouette. Instead the civilian
bodies use the A/a slots and a COLOURWAYS table swaps them, which is how it
would work on the watch too: one sprite, a two-entry palette, and the same
sedan is a different car each time it comes past. Twenty-nine civilian variants
here cost seven sprites.

Service vehicles are NOT recoloured — a green ambulance or a purple school bus
is worse than no variety at all, so those carry fixed colours and earn their
variety from distinct silhouettes instead (pumper vs ladder, boom vs flatbed).

THE CONSTRAINT THAT SHAPES ALL OF THIS: there is no spare lane. On emery the
sidewalk ends at y=205, the kerb is y=206, and the sunrise/sunset row occupies
y=204..224 — straight across the road. Every sprite is therefore at most 11
rows with the wheels in the last three, drawn on a baseline of STREET_Y - 1.
The first pass drew them 13 rows tall two pixels lower and the chrome ate the
bottom half of every one, wheels included.

Everything faces LEFT, so a crossing runs right to left, matching the fly-bys.
"""

# ---------------------------------------------------------------- palette ---
COLOURS = {
    'K': (0, 0, 0),        'g': (85, 85, 85),     'G': (170, 170, 170),
    'W': (255, 255, 255),  'S': (170, 170, 170),  'C': (85, 170, 255),
    'R': (255, 0, 0),      'r': (170, 0, 0),      'O': (255, 170, 0),
    'Y': (255, 255, 0),    'B': (0, 85, 170),     'b': (0, 0, 170),
    'N': (0, 170, 0),      'n': (0, 85, 0),       'T': (170, 85, 0),
}

# name -> (body, body shadow). Every value is on Pebble's 4-level palette.
COLOURWAYS = {
    'red':    ((255, 0, 0),     (170, 0, 0)),
    'blue':   ((0, 85, 170),    (0, 0, 170)),
    'white':  ((255, 255, 255), (170, 170, 170)),
    'green':  ((0, 170, 0),     (0, 85, 0)),
    'tan':    ((255, 170, 85),  (170, 85, 0)),
    'grey':   ((170, 170, 170), (85, 85, 85)),
    'black':  ((85, 85, 85),    (0, 0, 0)),
    'teal':   ((85, 170, 170),  (0, 85, 85)),
    'maroon': ((170, 0, 0),     (85, 0, 0)),
    'cream':  ((255, 255, 170), (170, 170, 85)),
}

CIVILIAN = ('red', 'blue', 'white', 'green', 'tan', 'grey', 'black', 'teal')

# ------------------------------------------------------- civilian bodies ----

SEDAN = (
    ".......ggggggg........",
    ".....ggCCCCCCCgg......",
    "...AAAAAAAAAAAAAAAA...",
    "..AAAAAAAAAAAAAAAAAA..",
    ".YAAAAAAAAAAAAAAAAAAr.",
    ".AAAAAAAAAAAAAAAAAAAA.",
    "..aaaaaaaaaaaaaaaaaa..",
    "...KKK..........KKK...",
    "..KKGKK........KKGKK..",
    "...KKK..........KKK...",
)

# Longer roof, squared tail — reads as a wagon rather than a saloon.
WAGON = (
    ".....gggggggggggg.....",
    "...ggCCCCCCCCCCCCgg...",
    "..AAAAAAAAAAAAAAAAAAA.",
    ".AAAAAAAAAAAAAAAAAAAAA",
    ".YAAAAAAAAAAAAAAAAAAAr",
    ".AAAAAAAAAAAAAAAAAAAAA",
    "..aaaaaaaaaaaaaaaaaaa.",
    "...KKK...........KKK..",
    "..KKGKK.........KKGKK.",
    "...KKK...........KKK..",
)

HATCHBACK = (
    ".....gggggggg.....",
    "...ggCCCCCCCgg....",
    "..AAAAAAAAAAAAAA..",
    ".AAAAAAAAAAAAAAAA.",
    ".YAAAAAAAAAAAAAAr.",
    ".AAAAAAAAAAAAAAAA.",
    "..aaaaaaaaaaaaaa..",
    "...KKK......KKK...",
    "..KKGKK....KKGKK..",
    "...KKK......KKK...",
)

PICKUP = (
    "...AAAAAAA............",
    ".ggAAAAAAA............",
    ".gCCgAAAAA............",
    "AAAAAAAAAAAAAAAAAAAAAA",
    "YAAAAAAAAAAAAAAAAAAAAr",
    "AAAAAAAAAggggggggggAAA",
    "AAAAAAAAAggggggggggAAA",
    "aaaaaaaaaaaaaaaaaaaaaa",
    "..KKK.............KKK.",
    ".KKGKK...........KKGKK",
    "..KKK.............KKK.",
)

# Same cab, loaded bed — the farm version of the pickup.
PICKUP_LOAD = (
    "...AAAAAAA...TTTTTT...",
    ".ggAAAAAAA..TTTTTTTT..",
    ".gCCgAAAAA.TTTTTTTTTT.",
    "AAAAAAAAAAAAAAAAAAAAAA",
    "YAAAAAAAAAAAAAAAAAAAAr",
    "AAAAAAAAAggggggggggAAA",
    "AAAAAAAAAggggggggggAAA",
    "aaaaaaaaaaaaaaaaaaaaaa",
    "..KKK.............KKK.",
    ".KKGKK...........KKGKK",
    "..KKK.............KKK.",
)

VAN = (
    "..AAAAAAAAAAAAAAAA..",
    ".gCCgAAAAAAAAAAAAAA.",
    "AAAAAAAAAAAAAAAAAAAA",
    "AAAAAAAAAAAAAAAAAAAA",
    "AAAAAGGGGGGGGGGAAAAA",
    "YAAAAGGGGGGGGGGAAAAr",
    "AAAAAAAAAAAAAAAAAAAA",
    "aaaaaaaaaaaaaaaaaaaa",
    "..KKK..........KKK..",
    ".KKGKK........KKGKK.",
    "..KKK..........KKK..",
)

BOX_TRUCK = (
    "....AAAAAAAAAAAAAAAAAAAA",
    "..ggAAAAAAAAAAAAAAAAAAAA",
    ".gCCgAAAAAAAAAAAAAAAAAAA",
    "AAAAAAAAAAAAAAAAAAAAAAAA",
    "AAAAAAAAAAAAAAAAAAAAAAAA",
    "YAAAAAAAAAAAAAAAAAAAAAAr",
    "AAAAAAAAAAAAAAAAAAAAAAAA",
    "aaaaaaaaaaaaaaaaaaaaaaaa",
    "..KKK..............KKK..",
    ".KKGKK............KKGKK.",
    "..KKK..............KKK..",
)

CAMPER = (
    "..AAAAAAAAAAAAAAAAAAAAAA",
    "..AAAAAAAAAAAAAAAAAAAAAA",
    ".gCCgAAAAAAAAAAAAAAAAAAA",
    "AAAAAAAACCCCAAAACCCCAAAA",
    "AAAAAAAAAAAAAAAAAAAAAAAA",
    "YAAAAAAAAAAAAAAAAAAAAAAr",
    "AAAAAAAAAAAAAAAAAAAAAAAA",
    "aaaaaaaaaaaaaaaaaaaaaaaa",
    "..KKK..............KKK..",
    ".KKGKK............KKGKK.",
    "..KKK..............KKK..",
)

# ---------------------------------------------------- service, fixed art ----

SCHOOL_BUS = (
    ".YYYYYYYYYYYYYYYYYYYYYYYY.",
    "YYYYYYYYYYYYYYYYYYYYYYYYYY",
    "YCCYYCCYYCCYYCCYYCCYYCCYYY",
    "YYYYYYYYYYYYYYYYYYYYYYYYYY",
    "KKKKKKKKKKKKKKKKKKKKKKKKKK",
    "YYYYYYYYYYYYYYYYYYYYYYYYYY",
    "OYYYYYYYYYYYYYYYYYYYYYYYYr",
    "gggggggggggggggggggggggggg",
    "..KKK................KKK..",
    ".KKGKK..............KKGKK.",
    "..KKK................KKK..",
)

SHORT_BUS = (
    "...YYYYYYYYYYYYYYYY.",
    ".ggYYYYYYYYYYYYYYYY.",
    ".gCCgYYYYYCCYYCCYYYY",
    "YYYYYYYYYYYYYYYYYYYY",
    "KKKKKKKKKKKKKKKKKKKK",
    "YYYYYYYYYYYYYYYYYYYY",
    "OYYYYYYYYYYYYYYYYYYr",
    "gggggggggggggggggggg",
    "..KKK..........KKK..",
    ".KKGKK........KKGKK.",
    "..KKK..........KKK..",
)

POLICE_CAR = (
    "........R.B...........",
    ".......ggggg..........",
    ".....ggCCCCCgg........",
    "...WWWWWWWWWWWWWWWW...",
    "..WWWWWWWWWWWWWWWWWW..",
    ".YWWWWbbbbbbbWWWWWWWr.",
    ".WWWWWbbbbbbbWWWWWWWW.",
    "..GGGGGGGGGGGGGGGGGG..",
    "...KKK..........KKK...",
    "..KKGKK........KKGKK..",
    "...KKK..........KKK...",
)

SHERIFF_SUV = (
    "......R.B...........",
    "...WWWWWWWWWWWWWWWW.",
    ".ggCCCgCCCCgCCCCgWW.",
    "WWWWWWWWWWWWWWWWWWWW",
    "WWWWWWWWWWWWWWWWWWWW",
    "WWWWWnnnnnnnnnWWWWWW",
    "YWWWWWWWWWWWWWWWWWWr",
    "GGGGGGGGGGGGGGGGGGGG",
    "..KKK..........KKK..",
    ".KKGKK........KKGKK.",
    "..KKK..........KKK..",
)

FIRE_PUMPER = (
    "....RRRRRRRRRRRRRRRRRRRR",
    "..ggRRRRRRRRRRRRRRRRRRRR",
    ".gCCgRRRRRRRRRRRRRRRRRRR",
    "RRRRRRSSSSSSSSSSSSSSRRRR",
    "RRRRRRSSSSSSSSSSSSSSRRRR",
    "YRRRRRRRRRRRRRRRRRRRRRRr",
    "RRRRRRRRRRRRRRRRRRRRRRRR",
    "GGGGGGGGGGGGGGGGGGGGGGGG",
    "..KKK.......KKK.....KKK.",
    ".KKGKK.....KKGKK...KKGKK",
    "..KKK.......KKK.....KKK.",
)

FIRE_LADDER = (
    "..SSSSSSSSSSSSSSSSSSSSSSSSSS",
    "....RRRRRRRRRRRRRRRRRRRRRRRR",
    "..ggRRRRRRRRRRRRRRRRRRRRRRRR",
    ".gCCgRRRRRRRRRRRRRRRRRRRRRRR",
    "RRRRRRRRRRRRRRRRRRRRRRRRRRRR",
    "YRRRRRRRRRRRRRRRRRRRRRRRRRRr",
    "RRRRRRRRRRRRRRRRRRRRRRRRRRRR",
    "GGGGGGGGGGGGGGGGGGGGGGGGGGGG",
    "..KKK........KKK.......KKK..",
    ".KKGKK......KKGKK.....KKGKK.",
    "..KKK........KKK.......KKK..",
)

AMBULANCE = (
    "......R.B.............",
    "...WWWWWWWWWWWWWWWWWW.",
    ".ggWWWWWWWWWWWWWWWWWW.",
    ".gCCgWWWWWWWWWWWWWWWW.",
    "WWWWWWWWWWWWWWWWWWWWWW",
    "WWWWWRRRRRRRRRRRWWWWWW",
    "YWWWWWWWWWWWWWWWWWWWWr",
    "RRRRRRRRRRRRRRRRRRRRRR",
    "..KKK.............KKK.",
    ".KKGKK...........KKGKK",
    "..KKK.............KKK.",
)

MAIL_TRUCK = (
    "...WWWWWWWWWWWWWW.",
    ".ggWWWWWWWWWWWWWW.",
    ".gCCgWWWWWWWWWWWW.",
    "WWWWWWWWWWWWWWWWWW",
    "bbbbbbbbbbbbbbbbbb",
    "YWWWWWWWWWWWWWWWWr",
    "WWWWWWWWWWWWWWWWWW",
    "GGGGGGGGGGGGGGGGGG",
    "..KKK........KKK..",
    ".KKGKK......KKGKK.",
    "..KKK........KKK..",
)

TOW_BOOM = (
    "..............SSSSSS..",
    "............SSS.......",
    "...TTTTTTT.SS.........",
    ".ggTTTTTTTSS..........",
    ".gCCgTTTTTTTTTTTTTTTT.",
    "TTTTTTTTTTTTTTTTTTTTTT",
    "YTTTTTTTTTTTTTTTTTTTTr",
    "gggggggggggggggggggggg",
    "..KKK.............KKK.",
    ".KKGKK...........KKGKK",
    "..KKK.............KKK.",
)

TOW_FLATBED = (
    "...TTTTTTT............",
    ".ggTTTTTTT............",
    ".gCCgTTTTTTTTTTTTTTTT.",
    "TTTTTTTTTTTTTTTTTTTTTT",
    "TTTTTTTTTGGGGGGGGGGGGG",
    "YTTTTTTTTGGGGGGGGGGGGr",
    "TTTTTTTTTTTTTTTTTTTTTT",
    "gggggggggggggggggggggg",
    "..KKK.............KKK.",
    ".KKGKK...........KKGKK",
    "..KKK.............KKK.",
)

DUMP_TRUCK = (
    "....GGGGGGGGGGGGGGGG..",
    "..GGGGGGGGGGGGGGGGGG..",
    ".ggGGGGGGGGGGGGGGGGG..",
    ".gCCgOOOOOOOOOOOOOOO..",
    "OOOOOOOOOOOOOOOOOOOOOO",
    "YOOOOOOOOOOOOOOOOOOOOr",
    "OOOOOOOOOOOOOOOOOOOOOO",
    "gggggggggggggggggggggg",
    "..KKK.......KKK..KKK..",
    ".KKGKK.....KKGKK.KKGKK",
    "..KKK.......KKK..KKK..",
)

TRACTOR = (
    "........AAAAAAA.....",
    "......AACCCCCAA.....",
    "......AAAAAAAAA.....",
    "...AAAAAAAAAAAAAA...",
    ".YAAAAAAAAAAAAAAAA..",
    "...AAAAAAAAAAAAAA...",
    "..KKK....KKKKKKK....",
    ".KKKKK..KKKKKKKKK...",
    ".KKGKK..KKKKGKKKK...",
    ".KKKKK..KKKKKKKKK...",
    "..KKK....KKKKKKK....",
)

# Blue stripe, not red: with a red stripe this was indistinguishable from the
# ambulance at a glance, and they are the two most similar shapes in the set.
ICE_CREAM = (
    ".......O..............",
    "...WWWWWWWWWWWWWWWWWW.",
    ".ggWWWWWWWWWWWWWWWWWW.",
    ".gCCgWWWWWWWWWWWWWWWW.",
    "WWWWWWWWWWWWWWWWWWWWWW",
    "WWWWCCCCCCCCCCCCWWWWWW",
    "YWWWWWWWWWWWWWWWWWWWWr",
    "BBBBBBBBBBBBBBBBBBBBBB",
    "..KKK.............KKK.",
    ".KKGKK...........KKGKK",
    "..KKK.............KKK.",
)

SNOW_PLOUGH = (
    "....OOOOOOOOOOOOOOOOOOOO",
    "..ggOOOOOOOOOOOOOOOOOOOO",
    "GgCCgOOOOOOOOOOOOOOOOOOO",
    "GOOOOOOOOOOOOOOOOOOOOOOO",
    "GOOOOOOOOOOOOOOOOOOOOOOO",
    "GYOOOOOOOOOOOOOOOOOOOOOr",
    "GOOOOOOOOOOOOOOOOOOOOOOO",
    "GGGGGGGGGGGGGGGGGGGGGGGG",
    "G.KKK..............KKK..",
    "..KKGKK...........KKGKK.",
    "...KKK..............KKK.",
)

# Floats are recoloured too, but from a themed set rather than the civilian
# one — a parade float's whole job is to be the colour of the occasion.
PARADE_FLOAT = (
    ".......R.W.B................",
    "....AAAAAAAAAAAAAAAAAAAA....",
    "...AAAAAAAAAAAAAAAAAAAAAA...",
    "..RRRRRRRRRRRRRRRRRRRRRRRR..",
    "..WWWWWWWWWWWWWWWWWWWWWWWW..",
    "..BBBBBBBBBBBBBBBBBBBBBBBB..",
    "..aaaaaaaaaaaaaaaaaaaaaaaa..",
    "...gggggggggggggggggggggg...",
    "....KKK..............KKK....",
    "...KKGKK............KKGKK...",
    "....KKK..............KKK....",
)


# name, sprite, weight, when, colourways, parks-at-the-kerb
#
# `park` is a separate question from the weights: a fire engine and a
# school bus drive past, they do not sit outside the bakery all afternoon.
# The parked slots draw only from vehicles flagged True.
#
# Rarity tiers follow the Pixel City fly-by scheme, already tuned there:
# 240 common / 80 uncommon / 12 rare / 1 practically never. The spread has to
# be this wide to mean anything, because something crosses every couple of
# hours — a narrow set puts the rarity on screen every few days.
#
# 'when' gates a vehicle to a condition rather than weighting it down:
#   any      always eligible
#   day      daylight only — a school bus at 2am is jarring, not rare
#   winter   only when the season is winter
#   holiday  only during a holiday window
ROSTER = [
    ("Sedan",           SEDAN,        240, "any",     CIVILIAN,  True),
    ("Pickup",          PICKUP,       200, "any",     CIVILIAN,  True),
    ("Hatchback",       HATCHBACK,    180, "any",     CIVILIAN,  True),
    ("Wagon",           WAGON,        160, "any",     CIVILIAN,  True),
    ("Panel van",       VAN,          140, "day",     ('white', 'tan', 'blue', 'grey'), True),
    ("Loaded pickup",   PICKUP_LOAD,  100, "day",     ('red', 'blue', 'green', 'tan'), True),
    ("Mail truck",      MAIL_TRUCK,   100, "day",     None,      True),
    ("School bus",      SCHOOL_BUS,    90, "day",     None,      False),
    ("Box truck",       BOX_TRUCK,     80, "day",     ('white', 'tan', 'teal'), True),
    ("Police cruiser",  POLICE_CAR,    70, "any",     None,      True),
    ("Tractor",         TRACTOR,       60, "day",     ('green', 'red'), True),
    ("Sheriff SUV",     SHERIFF_SUV,   40, "any",     None,      True),
    ("Short bus",       SHORT_BUS,     36, "day",     None,      False),
    ("Camper",          CAMPER,        30, "day",     ('white', 'cream', 'tan'), True),
    ("Ambulance",       AMBULANCE,     24, "any",     None,      False),
    ("Tow truck (boom)", TOW_BOOM,     20, "any",     None,      False),
    ("Dump truck",      DUMP_TRUCK,    18, "day",     None,      False),
    ("Tow (flatbed)",   TOW_FLATBED,   16, "any",     None,      True),
    ("Fire pumper",     FIRE_PUMPER,   14, "any",     None,      False),
    ("Fire ladder",     FIRE_LADDER,   10, "any",     None,      False),
    ("Ice cream truck", ICE_CREAM,     12, "day",     None,      False),
    ("Snow plough",     SNOW_PLOUGH,  120, "winter",  None,      False),
    ("Parade float",    PARADE_FLOAT, 200, "holiday", ('green', 'red', 'blue'), False),
]


def size(sprite):
    return max(len(r) for r in sprite), len(sprite)


def variants(entry):
    """Every (label, colourway) this roster entry can appear as."""
    name, sprite, weight, when, ways, _park = entry
    if not ways:
        return [(name, None)]
    return [("%s — %s" % (name, w), w) for w in ways]


def draw(cv, sprite, x0, y0, way=None):
    """Blit a sprite with its BOTTOM-LEFT at (x0, y0) — vehicles sit on a road,
    so the baseline is the useful anchor, not the top.

    `way` names a COLOURWAYS entry; 'A'/'a' resolve through it. A sprite with
    no A/a is unaffected, so passing a colourway to a fixed-art vehicle is
    harmless rather than an error.
    """
    body, shadow = COLOURWAYS.get(way, (None, None))
    w, h = size(sprite)
    for j, row in enumerate(sprite):
        for i, ch in enumerate(row):
            if ch == '.':
                continue
            if ch == 'A':
                c = body or COLOURS['W']
            elif ch == 'a':
                c = shadow or COLOURS['g']
            else:
                c = COLOURS.get(ch)
            if c:
                cv.put(x0 + i, y0 - h + 1 + j, c)


def total_variants():
    return sum(len(variants(e)) for e in ROSTER)


def check_roster():
    """A colourway on a sprite with no A/a slots is a lie: the label promises a
    colour the art cannot show. The snow plough shipped that way in the first
    variant pass — labelled 'grey', rendered orange — so this is asserted
    rather than left to the eye, which read it as correct."""
    problems = []
    for name, sprite, _w, _when, ways, _park in ROSTER:
        slots = any('A' in r or 'a' in r for r in sprite)
        if ways and not slots:
            problems.append("%s lists colourways but has no A/a slots" % name)
        if slots and not ways:
            problems.append("%s has A/a slots but no colourways" % name)
        if max(len(r) for r in sprite) > 32:
            problems.append("%s is wider than 32px" % name)
        if len(sprite) > 11:
            problems.append("%s is taller than 11 rows — the chrome will "
                            "cover its wheels" % name)
    return problems

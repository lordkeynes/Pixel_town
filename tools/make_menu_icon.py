#!/usr/bin/env python3
"""Draw the launcher menu icon: one Main Street storefront.

    python3 tools/make_menu_icon.py

A Pebble `menuIcon` is a **mask**, not a picture. The system picks the colour
and reads the opaque pixels as the shape -- black on the launcher's highlight,
inverted again on the row that is selected. This face used to ship a 25x25
colour mini-scene with all 625 pixels opaque, which is not a silhouette of
anything: in the launcher it came out as a solid filled block.

Two rules, and this file exists to keep them:

**Opaque BLACK on transparent.** Drawn in white it still builds and installs,
but comes out inverted -- the mark vanishing and its surroundings showing.

**Exactly two pixel values, no antialiasing.** The icon is 1-bit. Anything
that leaves partial alpha at the edges quantises unpredictably and furs them,
so this draws straight at 25x25 in integer pixel steps rather than
supersampling and resizing down.

The face is a row of storefronts, and the row is what has to go. Two shops side
by side, solid enough to read as buildings, cost more ink than the whole icon
has; drawn as outlines instead they stop being buildings and become a lattice.

So the icon zooms in on one shop and keeps the vocabulary that says Main Street
rather than downtown: a stepped false front, an awning running the full width
with a striped valance under it, a display window, and a door that reaches the
ground. The awning is the piece doing most of the work -- it is the one thing
here that a skyline never has, which is what keeps this from colliding with
Pixel City's mark.

The door is deliberately off to one side and taller than the window. Centred
and matched, the three openings read as three identical windows instead of a
shopfront.
"""

import os

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "resources", "images", "menu_icon.png")

SIZE = 25
INK = (0, 0, 0, 255)
CLEAR = (0, 0, 0, 0)


def row(g, y, x0, x1, on=True):
    """Set (or clear) an inclusive horizontal run, clipped to the icon."""
    if 0 <= y < SIZE:
        for x in range(max(0, x0), min(SIZE - 1, x1) + 1):
            g[y][x] = 1 if on else 0


def shape():
    """The mark, as a grid of 0/1. Integer steps only -- see the docstring."""
    g = [[0] * SIZE for _ in range(SIZE)]
    for y in (2, 3):                       # stepped false front
        row(g, y, 9, 15)
    for y in (4, 5):
        row(g, y, 3, 21)

    for y in (8, 9):                       # awning, full width
        row(g, y, 0, 24)
    for x in range(0, 25, 2):              # striped valance
        row(g, 10, x, x)

    for y in range(15, 20):                # display window
        row(g, y, 2, 11)
    for y in range(15, SIZE):              # door, taller and to one side
        row(g, y, 16, 20)
    return g


def main():
    g = shape()
    im = Image.new("RGBA", (SIZE, SIZE), CLEAR)
    px = im.load()
    for y in range(SIZE):
        for x in range(SIZE):
            if g[y][x]:
                px[x, y] = INK
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    im.save(OUT)

    # Report what actually landed: "it built" is not the same as "it is a
    # valid 1-bit mask".
    colours = {}
    for y in range(SIZE):
        for x in range(SIZE):
            colours[px[x, y]] = colours.get(px[x, y], 0) + 1
    ink = colours.get(INK, 0)
    print(OUT)
    print("  %dx%d, %d distinct pixel values, %d ink px"
          % (SIZE, SIZE, len(colours), ink))
    if len(colours) != 2:
        print("  WARNING: expected exactly 2 (ink + clear)")
    if not 144 <= ink <= 240:
        print("  WARNING: ink coverage looks off against the repo's 144-215")

    # An ASCII proof, so a broken shape is visible without opening the file.
    for y in range(SIZE):
        print("  " + "".join("#" if px[x, y][3] else "." for x in range(SIZE)))


if __name__ == "__main__":
    main()

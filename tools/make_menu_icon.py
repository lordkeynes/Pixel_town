#!/usr/bin/env python3
"""Draw the Pixel Town icon: one 25x25 pixel-art tile, used at every size.

    python3 tools/make_menu_icon.py            # writes the menu icon
    python3 tools/make_menu_icon.py --preview  # plus a comparison sheet in /tmp

Writes `resources/images/menu_icon.png` (25x25 RGBA, fully opaque) — the mark
that ships inside the PBW. The shared top-level `tools/make_icons.py` then
builds the 48/80/144 store icons by upscaling this same tile, the same way it
does for every other project, so there is one drawing behind every size.

Why draw it rather than crop a screenshot: Pixel Town's store icons used to be
a square crop of the night scene, and by 48px five storefronts, a treeline and
a row of parked cars are mud. An icon has one job at that size, which is to be
recognised. Two shops, a striped awning and a stepped roofline is the whole
vocabulary that survives — the same reduction the siblings make (one peak, one
skyline, one parasol).

Everything is on Pebble's 64-colour palette so the tile matches the face it
stands for.
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEST = os.path.join(ROOT, "resources", "images", "menu_icon.png")
N = 25

SKY      = (85, 170, 255)
SUN      = (255, 255, 0)
SUN_RIM  = (255, 170, 0)
ROOF     = (85, 85, 85)
RIM      = (85, 0, 0)
CREAM    = (255, 255, 170)
BRICK    = (170, 85, 0)
BRICK_D  = (85, 0, 0)
GLASS    = (0, 85, 170)
GLASS_L  = (85, 170, 255)
SIGN_A   = (85, 0, 0)
SIGN_B   = (0, 0, 85)
SIGN_TXT = (255, 255, 170)
AWN_R    = (255, 0, 0)
AWN_W    = (255, 255, 255)
WALK     = (170, 170, 170)
STREET   = (85, 85, 85)


def draw():
    """Two storefronts, a striped awning, a sun, and a stepped cornice line.

    The stepped roofline is deliberate: "a row of storefronts at one height is
    a wall; the same row stepping is a town" is the rule the whole face is
    built on, so the icon has to show it. That is what a single-storefront icon
    — which reads more cleanly at 25px — cannot say, and why this keeps two.

    A lamppost was tried on the seam and dropped: at this size it is one black
    column indistinguishable from the rim between the shops.
    """
    im = Image.new("RGBA", (N, N), SKY + (255,))
    px = im.load()

    def rect(x0, y0, x1, y1, c):
        for y in range(max(0, y0), min(N, y1 + 1)):
            for x in range(max(0, x0), min(N, x1 + 1)):
                px[x, y] = c + (255,)

    def dot(x, y, c):
        if 0 <= x < N and 0 <= y < N:
            px[x, y] = c + (255,)

    # --- sun, top left, well clear of the tallest cornice -------------------
    rect(3, 3, 5, 5, SUN)
    dot(4, 2, SUN_RIM); dot(4, 6, SUN_RIM)
    dot(2, 4, SUN_RIM); dot(6, 4, SUN_RIM)

    # --- right shop: brick, taller, stepped centre block --------------------
    rect(16, 6, 20, 7, ROOF)
    rect(16, 6, 20, 6, RIM)
    rect(12, 8, 24, 9, ROOF)
    rect(12, 8, 24, 8, RIM)
    rect(12, 10, 24, 21, BRICK)
    rect(24, 10, 24, 21, RIM)
    rect(14, 11, 17, 14, GLASS)
    rect(19, 11, 22, 14, GLASS)
    rect(13, 16, 23, 17, SIGN_B)
    for x in range(14, 23, 2):
        dot(x, 16, SIGN_TXT)                # lettering, abstracted to a dash
    rect(13, 19, 23, 21, GLASS_L)
    rect(18, 19, 18, 21, BRICK_D)

    # --- left shop: cream, lower, striped awning ----------------------------
    rect(0, 10, 11, 11, ROOF)
    rect(0, 10, 11, 10, RIM)
    rect(0, 12, 11, 21, CREAM)
    rect(0, 12, 0, 21, RIM)
    rect(11, 12, 11, 21, RIM)
    rect(2, 13, 4, 15, GLASS)
    rect(7, 13, 9, 15, GLASS)
    rect(1, 16, 10, 17, SIGN_A)
    for x in range(2, 10, 2):
        dot(x, 16, SIGN_TXT)
    for x in range(0, 12):
        rect(x, 18, x, 19, AWN_R if (x // 2) % 2 == 0 else AWN_W)
    rect(1, 20, 10, 21, GLASS_L)

    # --- ground: one row of sidewalk, two of street ------------------------
    rect(0, 22, 24, 22, WALK)
    rect(0, 23, 24, 24, STREET)
    return im


def main():
    im = draw()
    os.makedirs(os.path.dirname(DEST), exist_ok=True)
    im.save(DEST)
    print("wrote", DEST, im.size, im.mode)

    if "--preview" in sys.argv:
        # Written into the project, not a temp directory: a preview nobody can
        # open is not a preview. Compares the mark against its siblings at
        # every size it will actually be seen at.
        out = os.path.join(ROOT, "icons_preview.png")
        sibs = [("pixel-beach", "beach"), ("pixel-mountain", "mountain"),
                ("pixel-city", "city")]
        repo = os.path.dirname(ROOT)
        cols = [("pixel-town", im)]
        for d, label in sibs:
            q = os.path.join(repo, d, "resources", "images", "menu_icon.png")
            if os.path.exists(q):
                cols.append((label, Image.open(q)))
        sizes = (144, 80, 48, 25)
        pad, lab = 16, 22
        W = 110 + len(sizes) * (144 + pad)
        H = 24 + len(cols) * (144 + lab)
        sheet = Image.new("RGB", (W, H), (40, 40, 46))
        d_ = ImageDraw.Draw(sheet)
        fdir = "/usr/share/fonts/truetype/dejavu/"
        f = ImageFont.truetype(fdir + "DejaVuSans-Bold.ttf", 14)
        fs = ImageFont.truetype(fdir + "DejaVuSans.ttf", 12)
        for i, (name, art) in enumerate(cols):
            y = 24 + i * (144 + lab)
            d_.text((6, y + 62), name.replace("pixel-", "p-"), font=f,
                    fill=(235, 235, 240))
            for j, sz in enumerate(sizes):
                x = 110 + j * (144 + pad)
                cell = Image.new("RGB", (sz, sz), (20, 20, 24))
                cell.paste(art.convert("RGB").resize((sz, sz), Image.NEAREST), (0, 0))
                sheet.paste(cell, (x + (144 - sz) // 2, y + (144 - sz) // 2))
                if i == 0:
                    d_.text((x + 56, 6), str(sz), font=fs, fill=(150, 150, 160))
        sheet.save(out)
        print("preview ->", out)


if __name__ == "__main__":
    main()

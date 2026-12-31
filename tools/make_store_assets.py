#!/usr/bin/env python3
"""Build the App Store asset set from captured scene screenshots.

    python3 tools/make_store_assets.py

Reads store/<platform>/01_day.png, 02_night.png and 03_dusk.png (produced by
tools/capture_store.py) and writes:

    store/icon_80x80.png  icon_144x144.png        rounded square app icons
    store/menu_icon_25x25.png                     copy of the embedded icon
    store/preview.png                             day/night/dusk on emery
    store/preview_platforms.png                   the day scene on all three

Screenshots are copied at native resolution and only ever scaled by whole
numbers with NEAREST, because everything here is pixel art: a fractional
resize smears every edge the scene was drawn to land on.
"""
import json
import os
import shutil
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STORE = os.path.join(ROOT, "store")
FONT_DIR = "/usr/share/fonts/truetype/dejavu/"

# store name -> caption used on the banner
PICKS = [("01_day", None, "Day"),
         ("02_night", None, "Night"),
         ("03_dusk", None, "Dusk")]

# Emery is the reference face: the icons are cropped from it and it carries the
# main banner. The others get their own strip so a listing can show every build.
HERO = "emery"


def _platforms():
    pkg = json.load(open(os.path.join(ROOT, "package.json")))
    return [p for p in pkg["pebble"]["targetPlatforms"]
            if os.path.isdir(os.path.join(STORE, p))]


def rounded(im, radius):
    """Square image with rounded corners punched out of the alpha channel."""
    im = im.convert("RGBA")
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, im.size[0] - 1, im.size[1] - 1],
                                           radius=radius, fill=255)
    im.putalpha(mask)
    return im


def build_derived():
    """Icons and banner, from whatever 01/02/03 PNGs are already in store/.

    Kept separate so the three screenshots can be re-derived into icons and a
    banner without re-shooting them.
    """
    pkg = json.load(open(os.path.join(ROOT, "package.json")))
    name = pkg["pebble"]["displayName"]
    shots = {}
    for out, _src, label in PICKS:
        p = os.path.join(STORE, HERO, out + ".png")
        if not os.path.exists(p):
            sys.exit("missing %s — run tools/capture_store.py" % p)
        shots[out] = (Image.open(p).convert("RGB"), label)
    w, h = shots["02_night"][0].size

    # App icons are NOT built here. The shared top-level tools/make_icons.py
    # builds 48/80/144 for every project from its drawn 25x25 mark, so they
    # stay consistent across the family — same as pixel-beach.

    # --- menu icon: the very one embedded in the .pbw ----------------------
    menu_src = os.path.join(ROOT, "resources", "images", "menu_icon.png")
    if os.path.exists(menu_src):
        shutil.copy(menu_src, os.path.join(STORE, "menu_icon_25x25.png"))

    # --- listing banner ----------------------------------------------------
    Z = 2
    pw, ph = w * Z, h * Z
    pad, lab, menu_w = 10, 22, 120
    W = pad + 3 * (pw + pad) + menu_w + pad
    H = pad + ph + lab + pad
    banner = Image.new("RGB", (W, H), (24, 24, 28))
    d = ImageDraw.Draw(banner)
    f = ImageFont.truetype(FONT_DIR + "DejaVuSans-Bold.ttf", 13)
    for i, (out, _src, label) in enumerate(PICKS):
        x = pad + i * (pw + pad)
        banner.paste(shots[out][0].resize((pw, ph), Image.NEAREST), (x, pad))
        bb = d.textbbox((0, 0), label, font=f)
        d.text((x + (pw - bb[2]) // 2, pad + ph + 4), label, font=f,
               fill=(235, 235, 240))
    mx = pad + 3 * (pw + pad)
    mi_path = os.path.join(STORE, "menu_icon_25x25.png")
    if os.path.exists(mi_path):
        mi = Image.open(mi_path).convert("RGBA").resize((100, 100), Image.NEAREST)
        # The menu icon is a black silhouette on clear, so it needs a light tile.
        cell = Image.new("RGB", (100, 100), (255, 255, 255))
        cell.paste(mi, (0, 0), mi)
        banner.paste(cell, (mx, pad + (ph - 100) // 2))
        bb = d.textbbox((0, 0), "menu icon", font=f)
        d.text((mx + (100 - bb[2]) // 2, pad + (ph - 100) // 2 + 106),
               "menu icon", font=f, fill=(150, 150, 160))
    banner = banner.resize((1400, int(H * 1400 / W)), Image.LANCZOS)
    banner.save(os.path.join(STORE, "preview.png"))

    # --- second banner: the same scene on every build ----------------------
    # Each face keeps its own native aspect (144x168, 200x228, 260x260 round),
    # so they are scaled by whole numbers only and bottom-aligned rather than
    # stretched to a common height. Squashing a round face to match a
    # rectangular one is the one thing that would make this misleading.
    # Smallest screen first, so the strip reads as a size progression rather
    # than in whatever order package.json happens to list the targets.
    plats = sorted(_platforms(), key=lambda p: Image.open(
        os.path.join(STORE, p, "01_day.png")).width
        if os.path.exists(os.path.join(STORE, p, "01_day.png")) else 0)
    if len(plats) > 1:
        cells = []
        for p in plats:
            q = os.path.join(STORE, p, "01_day.png")
            if not os.path.exists(q):
                continue
            im = Image.open(q).convert("RGB")
            cells.append((im.resize((im.width * Z, im.height * Z), Image.NEAREST),
                          "%s  %dx%d" % (p, im.width, im.height)))
        if cells:
            cw = sum(c.width for c, _ in cells) + pad * (len(cells) + 1)
            ch = max(c.height for c, _ in cells) + pad * 2 + lab
            b2 = Image.new("RGB", (cw, ch), (24, 24, 28))
            d2 = ImageDraw.Draw(b2)
            x = pad
            for im, label in cells:
                b2.paste(im, (x, pad + (ch - pad * 2 - lab - im.height)))
                bb = d2.textbbox((0, 0), label, font=f)
                d2.text((x + (im.width - bb[2]) // 2, ch - lab), label, font=f,
                        fill=(235, 235, 240))
                x += im.width + pad
            b2 = b2.resize((1400, int(ch * 1400 / cw)), Image.LANCZOS)
            b2.save(os.path.join(STORE, "preview_platforms.png"))

    print("%s store assets -> %s" % (name, STORE))
    for f_ in sorted(os.listdir(STORE)):
        fp = os.path.join(STORE, f_)
        if os.path.isdir(fp):
            for g in sorted(os.listdir(fp)):
                print("    %s/%s" % (f_, g), Image.open(os.path.join(fp, g)).size)
        else:
            print("   ", f_, Image.open(fp).size)


def main():
    os.makedirs(STORE, exist_ok=True)
    build_derived()


if __name__ == "__main__":
    main()

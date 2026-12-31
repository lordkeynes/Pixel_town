#!/usr/bin/env python3
"""Shoot the three App Store screenshots at hand-picked points on the arc.

    python3 tools/capture_store.py            # all three
    python3 tools/capture_store.py 02_night   # just one

Writes store/<platform>/01_day.png, 02_night.png, 03_dusk.png and 04_rain.png
for every platform the package targets, then rebuilds the derived icons and banners via
make_store_assets.build_derived().

Why this exists rather than just running `pebble screenshot`: the emulator only
ever renders at the wall-clock time, and `pebble emu-set-time` no-ops. Shooting
by hand therefore gives whatever phase you happen to be working in — the first
pass at these came out as three near-identical night frames, which is useless
for a listing. So the scene is forced from C: this inserts PREVIEW-tagged
overrides into main.c, builds, shoots, and restores.

Sunrise and sunset are pinned too. They normally arrive from the phone, so
without pinning the sun's position on the arc — and thus the whole composition —
depends on whether the JS happened to answer before the shutter.

main.c is restored through atexit *and* signal handlers. A plain try/finally
does not survive the SIGTERM a timeout sends, and that is exactly how a forced
PREVIEW build gets left behind and shipped.
"""
import atexit
import json
import os
import shlex
import shutil
import signal
import subprocess
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_store_assets as M

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN = os.path.join(ROOT, "src", "c", "main.c")

# Sunrise 07:01, sunset 20:14 — a plausible late-summer day, pinned so the
# composition is reproducible.
RISE, SET = 421, 1214

# The calendar date is pinned as well. It picks the holiday dressing, the date
# in the status row and which vehicles are out, so an unpinned run shoots
# whatever day it happens to be: the 1.4 to 1.6 listings all showed Labor Day
# bunting for that reason. This is an ordinary Tuesday with no holiday on it,
# and with a camper and a tractor in town.
DATE = (2027, 8, 24)

# name, cur_min, weather code, cloud cover, temp, season, body, moon arc frac
#
# Day sits at frac 0.25: the sun clears the clock's baseline and lands left of
# centre, above the rooftops, instead of behind the digits at the apex.
# Dusk is necessarily near the end of the arc — that is what dusk is — so the
# sun grazes the rooflines and the warm sky carries the frame.
# Night forces the moon up, because whether it is actually up depends on the
# real lunar phase on the day you happen to run this.
# Rain is a fourth state now that the shopfronts light under a grey sky: a wet
# 15:00 with every shop open, which looks like neither the day nor the dusk
# shot. It is not in make_store_assets' PICKS — the 3-up banner is sized for
# three emery faces at 1x, and NEAREST cannot shrink pixel art to fit a fourth.
SHOTS = [
    ("01_day",   619,  0, 0,  68, "SEA_SUMMER", "sun",  None),
    ("02_night", 1330, 0, 0,  39, "SEA_SUMMER", "moon", 280),
    ("03_dusk",  1190, 0, 5,  55, "SEA_SUMMER", "sun",  None),
    ("04_rain",   900, 63, 90, 52, "SEA_SUMMER", "sun",  None),
]

# platform -> (width, height, status-plate rect to probe for a live frame).
# The plate sits at y=2 on the rectangular faces but at y=38 on the round one,
# where it has to be inset to the chord — so the validator cannot use one rect.
PLATFORMS = {
    "basalt": (144, 168, (4, 3, 140, 18)),
    "emery":  (200, 228, (4, 3, 196, 18)),
    "gabbro": (260, 260, (40, 39, 220, 54)),
}


def sh(cmd, t=300):
    return subprocess.run(cmd, shell=True, cwd=ROOT, capture_output=True, timeout=t)


def patch(base, cur_min, code, cover, temp, season, body, moon_frac):
    src = base

    include = "#include <string.h>\n"
    assert include in src, "include anchor moved"
    src = src.replace(include, include + (
        "static time_t preview_now(void) {  /* PREVIEW */\n"
        "    struct tm t = {.tm_year = %d, .tm_mon = %d, .tm_mday = %d,\n"
        "                   .tm_hour = %d, .tm_min = %d};\n"
        "    return mktime(&t);\n"
        "}\n"
        "#define time(p) preview_now()  /* PREVIEW */\n"
        % (DATE[0] - 1900, DATE[1] - 1, DATE[2], cur_min // 60, cur_min % 60)), 1)

    state = (
        "\n    cur_min = %d;  /* PREVIEW */"
        "\n    s_sunrise_min = %d; s_sunset_min = %d;  /* PREVIEW */"
        "\n    s_weather_code = %d; s_cloud_cover = %d;  /* PREVIEW */"
        "\n    s_temperature = %d; s_have_weather = true;  /* PREVIEW */"
        % (cur_min, RISE, SET, code, cover, temp))
    anchor = "    int cur_min = t ? (t->tm_hour * 60 + t->tm_min) : 0;"
    assert anchor in src, "cur_min anchor moved"
    src = src.replace(anchor, anchor + state, 1)

    src = src.replace("    update_season();",
                      "    update_season();\n    s_season = %s;  /* PREVIEW */" % season, 1)

    # Pin the displayed clock to the forced scene time. draw_ui() reads the
    # real wall clock, so without this the night shot is a dark street stamped
    # with whatever time the capture happened to run at — Pixel Mountain's
    # shipped store images show a moonlit lake at 08:31 for exactly this
    # reason. `t` stays in the condition so it does not become unused.
    clock = "    if (t) format_clock_time(t->tm_hour * 60 + t->tm_min, time_buf, sizeof(time_buf));"
    assert clock in src, "clock anchor moved"
    src = src.replace(
        clock,
        "    if (t) format_clock_time(%d, time_buf, sizeof(time_buf));  /* PREVIEW */"
        % cur_min, 1)

    if body == "moon":
        src = src.replace(
            "    bool sun_up = minute_in_window(cur_min, s_sunrise_min, s_sunset_min);",
            "    bool sun_up = false;  /* PREVIEW */", 1)
        src = src.replace(
            "    bool moon_up = minute_in_window(cur_min, moon_rise, moon_set);",
            "    bool moon_up = true;  /* PREVIEW */", 1)
        # A waxing gibbous reads as a moon rather than as a plain disc.
        src = src.replace("    int age1000 = moon_age_frac1000();",
                          "    int age1000 = 330;  /* PREVIEW */", 1)
        # Pin where on its arc the moon sits by reshaping its rise/set window.
        span, elapsed = 1000, moon_frac
        src = src.replace(
            "    int moon_rise = (moon_transit - 360 + 1440) % 1440;",
            "    int moon_rise = (cur_min - %d + 1440) %% 1440;  /* PREVIEW */" % elapsed, 1)
        src = src.replace(
            "    int moon_set = (moon_transit + 360) % 1440;",
            "    int moon_set = (cur_min + %d) %% 1440;  /* PREVIEW */" % (span - elapsed), 1)
    else:
        src = src.replace(
            "    bool moon_up = minute_in_window(cur_min, moon_rise, moon_set);",
            "    bool moon_up = false;  /* PREVIEW */", 1)
    return src


def looks_right(path, plat):
    """Reject blank frames and another project's watchface.

    A dead emulator screen is a uniform grey, which sails past any single
    "is there grey here?" test — so this wants three independent things: the
    right size for THIS platform, real colour variety, and the dark status
    plate actually present where that platform puts it.
    """
    w, h, (px0, py0, px1, py1) = PLATFORMS[plat]
    if not os.path.exists(path):
        return False, "no file"
    im = Image.open(path).convert("RGB")
    if im.size != (w, h):
        return False, "size %sx%s, expected %sx%s" % (im.size[0], im.size[1], w, h)
    px = im.load()
    if len(set(im.getdata())) < 10:
        return False, "too few colours (blank frame?)"
    dark = sum(1 for y in range(py0, py1) for x in range(px0, px1)
               if sum(px[x, y]) < 120)
    if dark < 300:
        return False, "status plate missing (%d dark px)" % dark
    return True, "ok"


def main():
    args = set(sys.argv[1:])
    only_shots = {a for a in args if a in {n for n, *_ in SHOTS}}
    only_plats = {a for a in args if a in PLATFORMS}

    pkg = json.load(open(os.path.join(ROOT, "package.json")))
    targets = [p for p in pkg["pebble"]["targetPlatforms"] if p in PLATFORMS]
    if only_plats:
        targets = [p for p in targets if p in only_plats]

    bak = MAIN + ".store"
    shutil.copy(MAIN, bak)

    def restore():
        if os.path.exists(bak):
            shutil.copy(bak, MAIN)
            os.remove(bak)
            sh("pebble build")
            print("restored shipped source", flush=True)

    atexit.register(restore)
    for sg in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sg, lambda *a: sys.exit(1))

    base = open(bak).read()
    assert "/* PREVIEW */" not in base, "main.c already contains PREVIEW overrides"

    failed = []
    for plat in targets:
        os.makedirs(os.path.join(M.STORE, plat), exist_ok=True)
        print("%s: booting emulator..." % plat, flush=True)
        sh("pebble kill", t=60)
        sh("pebble wipe", t=60)
        sh("pebble build")
        sh("pebble install --emulator %s" % plat)
        sh("sleep 22", t=45)

        for (name, cur_min, code, cover, temp, season, body, frac) in SHOTS:
            if only_shots and name not in only_shots:
                continue
            open(MAIN, "w").write(
                patch(base, cur_min, code, cover, temp, season, body, frac))
            sh("pebble build")
            dest = os.path.join(M.STORE, plat, name + ".png")
            ok, why = False, "not attempted"
            for attempt in range(3):
                sh("pebble install --emulator %s" % plat)
                sh("sleep %d" % (7 + 4 * attempt), t=60)
                sh("pebble screenshot --no-open --emulator %s %s"
                   % (plat, shlex.quote(dest)))
                ok, why = looks_right(dest, plat)
                if ok:
                    break
                # A crashed or launcher-parked app looks identical to a bad
                # frame; a select press relaunches it.
                sh("pebble emu-button click select --emulator %s" % plat, t=60)
                sh("sleep 4", t=30)
            print("  %-7s %-9s %s" % (plat, name, "ok" if ok else "FAILED: " + why),
                  flush=True)
            if not ok:
                failed.append("%s/%s" % (plat, name))

    restore()
    atexit.unregister(restore)

    if failed:
        sys.exit("failed: %s" % ", ".join(failed))
    M.build_derived()


if __name__ == "__main__":
    main()

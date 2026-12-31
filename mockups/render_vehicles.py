"""Render the candidate traffic: a sprite sheet, then vehicles on the street.

    python3 render_vehicles.py     # -> shots_vehicles/
"""
import os

from PIL import Image, ImageDraw, ImageFont

from canvas import Canvas, W, H, draw_chrome, FONT_DIR
from scenes import scene_main_street, STREET_Y
import vehicles as V

OUT = 'shots_vehicles'
os.makedirs(OUT, exist_ok=True)

# One pixel above the kerb, not two below it. At STREET_Y+2 the sunrise/sunset
# row covered the wheels of everything; this puts the whole vehicle in the
# clear strip between the shopfronts and the chrome.
BASELINE = STREET_Y - 1


def sprite_sheet():
    """Every variant — sprite x colourway — at 4x with its name and tier."""
    Z = 4
    f = ImageFont.truetype(FONT_DIR + 'DejaVuSans-Bold.ttf', 16)
    fs = ImageFont.truetype(FONT_DIR + 'DejaVuSans.ttf', 11)
    cols, pad, top = 5, 16, 56
    cell_w = V.MAX_W * Z + pad
    cell_h = V.MAX_H * Z + 38
    items = []
    for entry in V.ROSTER:
        name, sp, weight, when, _ways, _park = entry
        for label, way in V.variants(entry):
            items.append((label, sp, way, weight, when))
    rows = (len(items) + cols - 1) // cols
    im = Image.new('RGB', (pad + cols * cell_w, top + rows * cell_h + 10),
                   (24, 24, 28))
    d = ImageDraw.Draw(im)
    d.text((pad, 14), 'Pixel Town — candidate traffic, %d variants from %d sprites'
           % (len(items), len(V.ROSTER)), font=f, fill=(235, 235, 240))
    d.text((pad, 36), 'civilian bodies recolour; service vehicles keep fixed art',
           font=fs, fill=(140, 140, 150))

    for i, (label, sp, way, weight, when) in enumerate(items):
        r, c = divmod(i, cols)
        x = pad + c * cell_w
        y = top + r * cell_h
        w, h = V.size(sp)
        cv = Canvas()
        V.draw(cv, sp, 0, h - 1, way)
        tile = cv.im.crop((0, 0, w, h)).resize((w * Z, h * Z), Image.NEAREST)
        # a mid-grey plate so white and pale vehicles stay visible on the sheet
        plate = Image.new('RGB', (w * Z + 6, h * Z + 6), (70, 70, 78))
        plate.paste(tile, (3, 3))
        im.paste(plate, (x, y))
        d.text((x, y + V.MAX_H * Z + 10), label, font=fs, fill=(235, 235, 240))
        d.text((x, y + V.MAX_H * Z + 24), '%s  w=%d' % (when, weight), font=fs,
               fill=(140, 140, 150))
    im.save(os.path.join(OUT, '_sprites.png'))
    print('sprites ->', OUT + '/_sprites.png', im.size, len(items), 'variants')


def scene(name, sprite, phase, x, cars, label, way=None):
    cv = Canvas()
    scene_main_street(cv, phase, cars=0)
    V.draw(cv, sprite, x, BASELINE, way)
    draw_chrome(cv, time_str={'day': '10:24', 'dusk': '19:47',
                              'night': '2:08'}[phase])
    cv.im.save('%s/%s.png' % (OUT, name))
    cv.im.resize((W * 3, H * 3), Image.NEAREST).save('%s/%s@3x.png' % (OUT, name))
    return cv.im, label


def crossing_strip():
    """One vehicle stepped across the frame, the way a five-minute crossing
    would actually play out on the wrist."""
    Z = 2
    f = ImageFont.truetype(FONT_DIR + 'DejaVuSans-Bold.ttf', 14)
    steps = [W - 4, 130, 84, 38, -18]
    ims = []
    for k, x in enumerate(steps):
        cv = Canvas()
        scene_main_street(cv, 'day', cars=0)
        V.draw(cv, V.SCHOOL_BUS, x, BASELINE)
        draw_chrome(cv, time_str='10:2%d' % k)
        ims.append(cv.im)
    pad = 10
    sheet = Image.new('RGB', (pad + len(ims) * (W * Z + pad), H * Z + 44),
                      (24, 24, 28))
    d = ImageDraw.Draw(sheet)
    d.text((pad, 10), 'a crossing, minute by minute — school bus, day',
           font=f, fill=(235, 235, 240))
    for i, im in enumerate(ims):
        sheet.paste(im.resize((W * Z, H * Z), Image.NEAREST),
                    (pad + i * (W * Z + pad), 32))
    sheet.save(os.path.join(OUT, '_crossing.png'))
    print('crossing ->', OUT + '/_crossing.png', sheet.size)


def in_scene():
    """A few vehicles mid-street, at the phase each is most likely to appear."""
    picks = [
        ('scene_sedan',  V.SEDAN,        'day',   92, 1, 'Sedan (red)',      'red'),
        ('scene_wagon',  V.WAGON,        'day',   88, 1, 'Wagon (teal)',     'teal'),
        ('scene_bus',    V.SCHOOL_BUS,   'day',   86, 1, 'School bus',       None),
        ('scene_ladder', V.FIRE_LADDER,  'day',   80, 1, 'Fire ladder',      None),
        ('scene_camper', V.CAMPER,       'dusk',  84, 1, 'Camper (cream)',   'cream'),
        ('scene_suv',    V.SHERIFF_SUV,  'night', 90, 2, 'Sheriff SUV',      None),
        ('scene_plough', V.SNOW_PLOUGH,  'day',   82, 1, 'Snow plough',      'grey'),
        ('scene_float',  V.PARADE_FLOAT, 'day',   82, 1, 'Parade float',     'green'),
        ('scene_tractor', V.TRACTOR,     'day',   96, 2, 'Tractor (green)',  'green'),
    ]
    Z = 2
    f = ImageFont.truetype(FONT_DIR + 'DejaVuSans-Bold.ttf', 14)
    tiles = []
    for name, sp, phase, x, cars, label, way in picks:
        im, lab = scene(name, sp, phase, x, cars, label, way)
        tiles.append((im, lab))
    pad, lab_h = 12, 26
    per = 3
    rows = (len(tiles) + per - 1) // per
    sheet = Image.new('RGB',
                      (pad + per * (W * Z + pad), pad + rows * (H * Z + lab_h)),
                      (24, 24, 28))
    d = ImageDraw.Draw(sheet)
    for i, (im, label) in enumerate(tiles):
        r, c = divmod(i, per)
        x = pad + c * (W * Z + pad)
        y = pad + r * (H * Z + lab_h)
        sheet.paste(im.resize((W * Z, H * Z), Image.NEAREST), (x, y))
        d.text((x, y + H * Z + 6), label, font=f, fill=(235, 235, 240))
    sheet.save(os.path.join(OUT, '_scenes.png'))
    print('scenes ->', OUT + '/_scenes.png', sheet.size)


problems = V.check_roster()
if problems:
    for p_ in problems:
        print('ROSTER PROBLEM:', p_)
    raise SystemExit(1)

sprite_sheet()
in_scene()
crossing_strip()

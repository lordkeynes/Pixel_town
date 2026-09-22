"""Render every candidate holiday dressing, plus a comparison sheet.

    python3 render_holidays.py

Each holiday gets all three sky phases saved individually, but the comparison
sheet shows day and night only: the decorations that matter divide almost
entirely into "reads by daylight" (bunting, pennants, pumpkins) and "reads
because it is lit" (string lights, jack-o'-lanterns, fireworks), and putting
those two side by side is the actual decision.
"""
import os

from PIL import Image, ImageDraw, ImageFont

from canvas import Canvas, W, H, draw_chrome, FONT_DIR
from holidays import HOLIDAYS, PHASES

OUT = 'shots_holiday'
ZOOM = 3
os.makedirs(OUT, exist_ok=True)

CLOCK = {'day': '10:24', 'dusk': '19:47', 'night': '2:08'}
DATES = {
    "1_valentines":   'Sat Feb 14',
    "2_memorial":     'Mon May 25',
    "3_fourth_july":  'Sat Jul 04',
    "4_labor":        'Mon Sep 07',
    "5_halloween":    'Sat Oct 31',
    "6_thanksgiving": 'Thu Nov 26',
    "7_christmas":    'Fri Dec 25',
    "8_new_year":     'Thu Dec 31',
}


def render(key, phase):
    cv = Canvas()
    HOLIDAYS[key][1](cv, phase)
    draw_chrome(cv, time_str=CLOCK[phase], date_str=DATES[key])
    return cv.im


def sheet():
    f = ImageFont.truetype(FONT_DIR + 'DejaVuSans-Bold.ttf', 15)
    fs = ImageFont.truetype(FONT_DIR + 'DejaVuSans.ttf', 12)
    cols = ('day', 'night')
    Z = 2
    sw, sh = W * Z, H * Z
    pad, top, left = 14, 40, 150
    ncol = len(cols)
    keys = list(HOLIDAYS)
    per_row = 4
    rows = (len(keys) + per_row - 1) // per_row
    cell_w = ncol * sw + 8
    sheet_w = left // 2 + per_row * (cell_w + pad)
    sheet_h = top + rows * (sh + 34)
    im = Image.new('RGB', (sheet_w, sheet_h), (24, 24, 28))
    d = ImageDraw.Draw(im)
    for i, key in enumerate(keys):
        r, c = divmod(i, per_row)
        x = left // 2 + c * (cell_w + pad)
        y = top + r * (sh + 34)
        for j, phase in enumerate(cols):
            im.paste(render(key, phase).resize((sw, sh), Image.NEAREST),
                     (x + j * (sw + 8), y))
        label = HOLIDAYS[key][0]
        d.text((x, y + sh + 6), label, font=fs, fill=(235, 235, 240))
        d.text((x, y + sh + 20), 'day / night', font=fs, fill=(130, 130, 140))
    d.text((left // 2, 12), 'Pixel Town — candidate holiday dressings',
           font=f, fill=(235, 235, 240))
    im.save(os.path.join(OUT, '_compare.png'))
    print('sheet ->', OUT + '/_compare.png', im.size)


for key in HOLIDAYS:
    for phase in PHASES:
        img = render(key, phase)
        img.save('%s/%s_%s.png' % (OUT, key, phase))
        img.resize((W * ZOOM, H * ZOOM), Image.NEAREST).save(
            '%s/%s_%s@%dx.png' % (OUT, key, phase, ZOOM))
    print('rendered', key)
sheet()

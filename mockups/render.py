"""Render every scene x every sky phase, plus a comparison sheet."""
import os
from PIL import Image, ImageDraw, ImageFont
from canvas import Canvas, W, H, draw_chrome, FONT_DIR
from scenes import SCENES, PHASES

OUT = 'shots'
ZOOM = 3
os.makedirs(OUT, exist_ok=True)


def render(name, phase, chrome=True):
    cv = Canvas()
    SCENES[name](cv, phase)
    if chrome:
        draw_chrome(cv, time_str={'day': '10:24', 'dusk': '19:47',
                                  'night': '2:08'}[phase])
    return cv.im


def sheet():
    f = ImageFont.truetype(FONT_DIR + 'DejaVuSans-Bold.ttf', 15)
    fs = ImageFont.truetype(FONT_DIR + 'DejaVuSans.ttf', 13)
    pad, top, left = 14, 46, 130
    sw, sh = W * ZOOM // 2, H * ZOOM // 2
    sheet_w = left + 3 * (sw + pad)
    sheet_h = top + 3 * (sh + pad)
    im = Image.new('RGB', (sheet_w, sheet_h), (24, 24, 28))
    d = ImageDraw.Draw(im)
    titles = {'A_main_street': 'A — Main Street row',
              'B_courthouse':  'B — Courthouse Square',
              'C_down_street': 'C — Down the Street'}
    for c, phase in enumerate(PHASES):
        x = left + c * (sw + pad)
        d.text((x + sw // 2 - 18, 18), phase.upper(), font=f, fill=(235, 235, 240))
    for r, name in enumerate(SCENES):
        y = top + r * (sh + pad)
        tag, label = [p.strip() for p in titles[name].split('—')]
        d.text((10, y + sh // 2 - 30), tag, font=f, fill=(235, 235, 240))
        for j, line in enumerate(label.split(' ', 1) if len(label) > 14
                                 else [label]):
            d.text((10, y + sh // 2 - 8 + j * 16), line, font=fs,
                   fill=(150, 150, 160))
        for c, phase in enumerate(PHASES):
            x = left + c * (sw + pad)
            im.paste(render(name, phase).resize((sw, sh), Image.NEAREST), (x, y))
    im.save(os.path.join(OUT, '_compare.png'))
    print('sheet ->', OUT + '/_compare.png', im.size)


for name in SCENES:
    for phase in PHASES:
        img = render(name, phase)
        img.save(f'{OUT}/{name}_{phase}.png')
        img.resize((W * ZOOM, H * ZOOM), Image.NEAREST).save(
            f'{OUT}/{name}_{phase}@{ZOOM}x.png')
    print('rendered', name)
sheet()

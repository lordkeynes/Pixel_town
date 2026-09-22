"""Render when the lights come on — the town going to sleep, and a wet
afternoon.

    python3 render_night.py     # -> shots_night/_curve.png, _weather.png

The point of the night strip is the middle of it. A binary "dark outside =
every window on" makes 03:00 look exactly like 20:00, which is the one thing a
small town never does. Here the display glass follows wall-clock trading hours
and the flats above the shops follow their own staggered curve, so the row
empties out over about four hours and refills from the bakery outwards.

The weather strip is the other axis, and the two lighting rules are genuinely
independent:

  * The display glass asks "is it dim?", so it lights at DUSK — not at sunset —
    and on a rainy or snowy afternoon. This is what a lit shop means: open,
    under a grey sky.
  * The flats ask "is the sun down?", anchored on sunset, so they stay dark all
    through a wet afternoon. Nobody switches the bedroom light on because it
    is raining.
  * The lampposts are on a photocell: dusk to dawn, plus a midday thunderstorm.
    Streetlights burning over a merely grey afternoon is the tell of a face
    with no daylight state at all.
"""
import os

from PIL import Image, ImageDraw, ImageFont

from canvas import Canvas, W, H, draw_chrome, FONT_DIR
from scenes import scene_main_street

OUT = 'shots_night'
os.makedirs(OUT, exist_ok=True)

SUNRISE, SUNSET = 412, 1214          # 06:52, 20:14 — a late-August day

FRAMES = [
    (19 * 60,            "daylight"),
    (20 * 60 + 20,       'sunset, all open'),
    (21 * 60,            'shops shut'),
    (22 * 60 + 45,       'flats thinning'),
    (0 * 60 + 30,        'one light left'),
    (3 * 60,             'dead of night'),
    (4 * 60 + 45,        'bakery on'),
    (6 * 60 + 15,        'cafe opens'),
    (7 * 60,             'daylight'),
]


def phase_for(cur_min):
    if abs(cur_min - SUNRISE) <= 30:
        return 'dusk'                       # the mock-ups share one warm palette
    if abs(cur_min - SUNSET) <= 30:
        return 'dusk'
    if SUNRISE < cur_min < SUNSET:
        return 'day'
    return 'night'


def frame(cur_min, weather='clear'):
    cv = Canvas()
    ph = phase_for(cur_min)
    scene_main_street(cv, ph, cars=2, cur_min=cur_min,
                      sunrise=SUNRISE, sunset=SUNSET, weather=weather)
    draw_chrome(cv, time_str='%d:%02d' % (cur_min // 60, cur_min % 60),
                sunrise='6:52', sunset='20:14')
    return cv.im


# The mock-up sky palette has one 'day' column, so these frames differ only in
# the lighting — which is the whole point of the sheet. On the watch the sky
# and the building tones go grey underneath as well.
WEATHER = [
    ('clear',  'clear — dark'),
    ('partly', 'partly — dark'),
    ('cloudy', 'overcast — lit'),
    ('rain',   'rain — lit'),
    ('snow',   'snow — lit'),
    ('storm',  'storm — lamps too'),
]


def sheet_of(title, cells, out):
    """cells: (image, bold caption, grey note, save-as basename or None)."""
    Z = 2
    pad, lab = 10, 34
    f = ImageFont.truetype(FONT_DIR + 'DejaVuSans-Bold.ttf', 15)
    fs = ImageFont.truetype(FONT_DIR + 'DejaVuSans.ttf', 12)
    per = 5
    rows = (len(cells) + per - 1) // per
    sheet = Image.new('RGB',
                      (pad + per * (W * Z + pad), 34 + rows * (H * Z + lab)),
                      (24, 24, 28))
    d = ImageDraw.Draw(sheet)
    d.text((pad, 10), title, font=f, fill=(235, 235, 240))
    for i, (im, cap, note, save_as) in enumerate(cells):
        r, c = divmod(i, per)
        x = pad + c * (W * Z + pad)
        y = 34 + r * (H * Z + lab)
        if save_as:
            im.save('%s/%s.png' % (OUT, save_as))
        sheet.paste(im.resize((W * Z, H * Z), Image.NEAREST), (x, y))
        d.text((x, y + H * Z + 5), cap, font=f, fill=(235, 235, 240))
        d.text((x + 4 + d.textlength(cap, font=f), y + H * Z + 7), note,
               font=fs, fill=(150, 150, 160))
    sheet.save(os.path.join(OUT, out))
    print(out, '->', os.path.join(OUT, out), sheet.size)


sheet_of('Pixel Town — the night lighting curve',
         [(frame(cur), '%d:%02d' % (cur // 60, cur % 60), note,
           '%02d%02d' % (cur // 60, cur % 60)) for cur, note in FRAMES],
         '_curve.png')

# 14:00 — every shop open, sun high, so nothing here is about the clock.
sheet_of('Pixel Town — daytime weather, 14:00 (all five shops open)',
         [(frame(14 * 60, w), w, note, 'weather_' + w)
          for w, note in WEATHER],
         '_weather.png')

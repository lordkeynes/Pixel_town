# Pixel Town

A pixel-art small-downtown watchface for Pebble, sibling to Pixel City, Pixel
Farm and Pixel Mountain and built on the same bones: a full-screen scene whose
sky, sun/moon arc, stars and weather all react to the time of day, real
sunrise/sunset from Open-Meteo, and current conditions.

    pebble build
    pebble install --emulator emery      # or basalt, or gabbro

**Targets: emery (200x228), basalt (144x168) and gabbro (260x260 round).**

Each platform gets its own hand-tuned table, not a scale factor — the scene is
pixel art, and multiplying storefront widths and band offsets by 144/200 lands
every careful edge on a fraction. More to the point, the three are not the same
problem: what actually drives each layout is how much open sky is left between
the clock's baseline and the tallest cornice.

| | screen | sky gap | shops | notes |
|---|---|---|---|---|
| basalt | 144x168 | 16px | 4 | shorter names, no steeple/tower |
| emery  | 200x228 | 26px | 5 | the reference layout |
| gabbro | 260x260 round | 16px | 6 | no vehicles at all |

Two consequences worth knowing before editing a table:

- **basalt trades under different signage.** At 144px across, five storefronts
  leaves 29px each, and "HARDWARE" is 31px of glyphs. Basalt gets four wider
  shops and the hardware store becomes TOOLS. A shop's usable sign width is
  `x1 - x0 - 8`; check any new name against `text_width()`.
- **gabbro has no vehicles, parked or moving.** Its street band only begins at
  y=232, and the sunrise/sunset row occupies y=216..236 across x=60..200 —
  exactly the kerb. Parked cars came out with the sun times printed straight
  through them, and below y=236 the circle has closed to the bezel, so there is
  nowhere else. Traffic was initially drawn there anyway and had the same
  problem; both are now behind `HAS_CARS`.

On all three the sun's disc is wider than the sky gap, so on all three the arc
apexes behind the clock's colon — the one part of the digits that is mostly
empty space.

## The scene

One block of Main Street as a flat elevation: bakery, hardware, cafe, books and
market, each with its own width, roofline, cornice style, facade colour,
painted sign board and awning. Behind them a wooded ridge, a church steeple and
the town water tower; in front, street trees, cast-iron lampposts, a hydrant, a
mailbox and cars at the kerb.

Lamp globes light at dusk and burn all night, the way municipal lighting does.
The shop windows are a longer story — see below.

The season moves the street trees through spring green, summer, autumn colour
and bare winter branches, and in winter lays snow along every cornice and
across the sidewalk.

## The street keeps its own hours

Windows are not a binary "dark outside = everything on" — that made 03:00 look
exactly like 20:00. Two independent things are modelled:

- **display glass** — is the shop *open*? Wall-clock trading hours, in
  `SHOP_LIGHTS`. Bakery 04:30, cafe 06:00, market 07:00, hardware 08:00,
  books 10:00.
- **upper windows** — is anyone *home*? The flats above, each with its own
  off-minute. One over the cafe burns until 03:00, so the small hours are not
  completely dead.

Trading hours are wall-clock **on purpose**: a cafe opens at six because that
is when cafes open, not because it is fifty minutes before sunrise — in
December that distinction is over an hour.

`SHOP_LIGHTS` is indexed in lockstep with `SHOPS[]` and a `_Static_assert`
enforces it, because a length mismatch there is an out-of-bounds read rather
than a visible glitch.

**The sign boards deliberately do not dim.** A real high street would go dark,
but the shop names are the only thing on this face that has to be read.

### What actually switches a light on

Three gates, and they are deliberately not the same test. Conflating them is
what produced the two bugs this section exists to prevent.

| | asks | `main.c` | on when |
|---|---|---|---|
| display glass | is it *dim*? | `lights_wanted()` | dusk, dawn, night, **or** rain/snow/storm/heavy overcast by day |
| upper windows | is the *sun* down? | `is_dark_now()` + `flat_mask()` | dusk to dawn only |
| lamp globes | would a *photocell* trip? | `is_dark_now() \|\| cat == WCAT_STORM` | dusk to dawn, plus a midday thunderstorm |

- **Dusk counts as dark.** The original test was a bare `sunrise <= t <= sunset`
  window, so the street stayed completely unlit through the whole half-hour of
  dusk ramp and then snapped on at once the minute the sun set. That included
  the lampposts, which this README had claimed lit at dusk since 1.0.0.
- **Gloom lights the shops but not the flats.** A shop trading under
  `get_sky_colors()`'s grey ramp with dark windows reads as *shut*. A bedroom
  does not — nobody switches the bedroom light on because it is raining. The
  two stay separate for free: `flat_mask()` is anchored on sunset and returns 0
  by its own arithmetic anywhere in the middle of the day, so widening
  `is_dark_now()` to include dusk did not leak into it. There is a test that
  holds that line.
- **Rain does not light the streetlights.** Municipal lamps run on a photocell,
  not a light meter, and streetlights burning over a merely grey afternoon is
  the tell of a face with no daylight state at all. A thunderstorm is the one
  daytime sky dark enough, so that one is allowed.
- **Holiday strings follow the shop windows, not the sun** (`holiday_lit()`).
  A snowy December afternoon with the storefronts glowing and the garland above
  them dark reads as a fault.

`tone_for()` has to agree with all of this: it decides whether the *buildings*
are drawn in noon colour or in the muted `TONE_DULL` column. Snow was missing
from its list, so a snowy afternoon drew a grey sky — `get_sky_colors()` puts
every non-clear category down the grey ramp — over a town still in full
daylight colour.

    python3 mockups/render_night.py     # -> shots_night/_curve.png, _weather.png

renders both axes: the overnight curve, and the six daytime skies side by side
at 14:00 with every shop open.

## Traffic

64 vehicle variants from 23 sprites. The art lives in `mockups/vehicles.py` and
`tools/gen_vehicle_tables.py` writes it into `main.c` between markers — never
edit the tables by hand, or the mock-ups stop being a preview of what the watch
draws.

Variants come from **recolouring, not more art**: civilian bodies carry `A`/`a`
palette slots and a colourway swaps them, so one sedan sprite is eight cars.
Service vehicles have no slots and must not be recoloured — a green ambulance
is worse than no variety at all — and vary by silhouette instead.

- **Parked cars** pick per slot from a hash of the day, the hour and the slot,
  so the kerb turns over about hourly. Redrawing the same minute always gives
  the same cars, which is what stops a redraw teleporting them. Only vehicles
  flagged `park` are eligible: a fire engine drives past, it does not sit
  outside the bakery all afternoon.
- **Traffic** crosses in a 5-minute window, stepping on the existing minute
  tick, so it costs no timer and no battery. It reports the span
  it covers so any parked car there is left out — the two cannot share the
  band, and a bus is long enough to cover two slots. Parade floats only come
  out in daylight on a holiday.

**Vehicles are sized against the shop doors.** A door on emery is 21px tall, so
a car is 13 rows and a truck 17–19, up to 44px long. They stand on
`STREET_Y - 1`, because the sunrise/sunset row sits straight across the road
below that and would cover their wheels. That originally capped every sprite
at 11 rows, which left the whole street driving toy cars; but the limit is only
on how far *down* a vehicle can go. At the kerb it is in front of the shops, so
it grows up against their glass instead. Holiday pumpkins, presents and the tree
are on the sidewalk behind, and are drawn before the vehicles for that reason.

After dark a passing vehicle has its headlights on. Parked ones do not.

## Holidays

Main Street decorates — which is why this face has holiday dressing where
Pixel Mountain deliberately does not. Bunting, pennants, wreaths and lights all
hang on a storefront row and have nowhere to go on a mountainside.

| | window | dressing |
|---|---|---|
| Valentine's | Feb 11–17 | red/white swags, a heart in each window, BE MINE |
| Memorial Day | Sat–Mon of the long weekend | patriotic swags, pennants, flags, MEMORIAL DAY |
| Fourth of July | Jul 1–7 | as above, plus fireworks after dark |
| Labor Day | Sat–Mon of the long weekend | as Memorial, LABOR DAY |
| Halloween | all October | orange/purple pennants and swags, cobwebs, jack-o'-lanterns, bats after dark |
| Thanksgiving | 4th Thu ± 3 days | autumn swags, wreaths, cornstalks, gourds, GIVE THANKS |
| Christmas | all December | lit cornice strings, garlanded lampposts, wreaths, a tree and presents |
| New Year | Dec 31 after dark → first light Jan 1 | December's lights plus fireworks and HAPPY NEW YEAR |

Three fall on computed weekdays — Memorial is the last Monday in May, Labor the
first Monday in September, Thanksgiving the fourth Thursday in November — and
are derived from today's own weekday rather than a calendar table, so there is
nothing to rot.

    python3 tools/holiday_calendar.py 2026 2027

prints exactly which days each dressing is active in any year, by compiling the
real `update_holiday()` and walking every day of the year through it. Use it
rather than working the dates out on paper — that is how the Labor Day bug
below was found.

**Labor Day's weekend can open in August.** The first Monday in September falls
anywhere from the 1st to the 7th, and when it lands on the 1st or 2nd the
Saturday and Sunday are Aug 30/31 — outside the September branch entirely. In
2025, 2031 and 2036 the holiday collapsed to a single day, and to two in 2030,
until an August branch was added. Memorial Day needs no equivalent: the last
Monday in May is never earlier than the 25th, so its weekend cannot leave May.

New Year sits **on top of** December's Christmas dressing rather than replacing
it, the way Pixel City does it: the lights do not come down for one night. It
only wins after dark, so Dec 31 by day is still Christmas.

Everything is behind the **Holiday decorations** toggle in the phone settings.

### The rule that governs all of it

Decoration goes above the sign band or below it, **never on it**. The shop
names are the only thing on this face that has to be read, and this rule got
broken twice — once in the mock-ups, where the per-shop motifs sat at
`GROUND_Y - 36` and every name came back with a wreath through it, and once in
the build, where flags bracketed off the lampposts turned HARDWARE into
"DWARE" and BOOKS into "OKS". A lamppost cannot carry a flag at all here: the
post only spans the sign band and the glass below it. The flags became the
per-shop motif instead, in the display window with the wreaths and hearts.

Swags carry their colour cycle on from one shop to the next. A shopfront only
fits two or three, so restarting the cycle at each one meant the blue of
red-white-and-blue, and most of the Pride rainbow, was never drawn. For the same
sort of reason the trees, hydrant and mailbox stand on the seams and by the
doors: the middle of each window belongs to the hearts, flags and wreaths.

## Where it came from

`mockups/` holds the Python pass that chose this scene: three candidates
(Main Street row, Courthouse Square, and a one-point-perspective view down the
street) rendered at emery's real size against Pebble's 64-colour palette,
before any watch code existed. `python3 mockups/render.py` still regenerates
all three. Scene A is what shipped; the other two are kept because they are
live candidates for later faces, not dead drafts.

## Layout notes for anyone changing this

- **Storefront bands are measured UP from the sidewalk, never down from the
  roof.** Roof heights vary per building and the ground floor does not. Derive
  the sign band from the roofline and it grows with the building until it
  swallows the upper-storey windows.
- **Rooflines must not be level.** A row of storefronts at one height is a
  wall; the same row stepping 96/102/108/110/114 is a town.
- **The digital clock owns y=20..70 dead centre** (emery). The celestial arc
  apexes at y=72 so the disc reaches y=60 — above the clock baseline, but at
  the apex the body sits at x=100, behind the colon.
- **Storefront coordinates are `uint16_t`, not `uint8_t`.** Gabbro is 260px
  wide and its last shop ends at x=259, which wrapped silently to 3 in a byte.
- **The wooded ridge has to straddle the lowest cornice.** Crest above y=114 or
  the buildings bury it entirely; fill down past y=114 or a band of bare sky
  shows underneath and the ridge appears to float.
- **Street furniture loses to signage.** Full-height lampposts drop their
  globes onto the sign boards, so the posts stand on the seams *between*
  storefronts and the trees are short enough to clear the boards.
- **Only sign boards with light lettering get darkened at night.** Darkening a
  board with dark lettering collapses the contrast — MARKET's dark red on
  orange became unreadable brown-on-brown.
- **The heavy-overcast lid is `STATUS_Y + depth` tall, not `depth`.** Ending it
  at `depth` works on emery, whose status plate sits at y=2, but gabbro's plate
  is at y=38: a lid stopping at y=34 stranded a light-grey arc in the crescent
  above it, cut off from the overcast sky by a band of black. It read as a
  rendering fault rather than as weather.
- **The ghost-sign gate is `UPPER_MIN + 10`.** At `+14` gabbro's HARDWARE — 31px
  of upper storey — silently lost its painted FEED advertisement.
- **The wooded ridge takes a snow dusting in winter.** With the street trees
  bare and the sidewalk white, a ridge still in full summer green behind them
  reads as a bug.

## Verifying changes

`pebble emu-set-time` frequently no-ops on this emulator — the clock keeps
showing real time and you screenshot the wrong phase without noticing. To check
dusk and night, temporarily pin `cur_min` at the top of `canvas_update_proc`
(1215 for dusk, 1330 for night), build, screenshot, then remove it. Always
confirm the override is gone before the final build.

For anything wider than one phase, drive it as a matrix rather than by hand.
Insert sentinel blocks in `canvas_update_proc` and rewrite them between builds
to force `cur_min`, `s_season` and `s_weather_code`, then loop
build → install → screenshot over the combinations you care about. Group by
platform, because switching emulators needs a `pebble kill && pebble wipe`
each time. Always md5 the resulting frames and assert they differ — identical
captures are the tell that an override silently failed to apply. Snapshot the
clean `main.c` before inserting the harness and restore from that snapshot
afterwards; do not try to unpick the edits by hand.

The paths worth sweeping, because none of them show up at whatever time you
happen to be working: dusk *before* sunset as well as after, night, winter (bare trees, snow on cornices and
sidewalk, dusted ridge), heavy overcast, rain and snowfall. Three of the bugs
listed above were only visible in that matrix, and two of them only on gabbro.

## Icons

    python3 tools/make_menu_icon.py --preview

Draws `resources/images/menu_icon.png` — one 25x25 colour tile, the mark that
ships inside the PBW. The repo-wide `tools/make_icons.py` then builds the
48/80/144 store icons by upscaling that same tile with NEAREST, the way it does
for every project in this repo.

These used to be a square crop of the night scene. By 48px five storefronts, a
treeline and a row of parked cars are mud — an icon has one job at that size,
which is to be recognised. The tile carries two shops, a striped awning and a
**stepped roofline**, because "a row of storefronts at one height is a wall;
the same row stepping is a town" is the rule the whole face is built on, and a
single-storefront icon cannot say it. A lamppost was tried on the seam and
dropped: at 25px it is one black column indistinguishable from the shop rim.

Pixel Town is in `DRAWN_ICONS` in `tools/banner_all.py`, which is what lets its
mark appear on the wide banner — that set exists because most projects still
crop screenshots, and those read as muddy thumbnails next to full captures.

## Store assets

    python3 tools/capture_store.py            # every platform x every scene
    python3 tools/capture_store.py 02_night   # one scene, all platforms
    python3 tools/capture_store.py gabbro     # one platform, all scenes
    python3 tools/make_store_assets.py        # re-derive icons/banners only

Writes twelve native captures — `store/<platform>/01_day.png`, `02_night.png`,
`03_dusk.png`, `04_rain.png` for each of basalt, emery and gabbro — plus
`menu_icon_25x25.png`, a `preview.png` banner showing day/night/dusk on emery,
and `preview_platforms.png` showing the day scene on all three builds.

It does **not** build the app icons or `banner_720x320.png`: those come from
the repo-wide `tools/make_icons.py` and `tools/banner_all.py`, which build every
project's set the same way. Same split as pixel-beach.

Pixel City and Pixel Mountain shoot emery only. This targets three platforms,
so a listing that shows one of them is under-selling two — hence the
per-platform directories and the second banner. The platform list comes from
`package.json`, so adding a target picks it up automatically.

Both banners scale by whole numbers with NEAREST and bottom-align the faces
rather than stretching them to a common height: squashing the round gabbro
face to match a rectangular one is the one thing that would make the strip
misleading.

Shooting these by hand does not work: the emulator only renders at the wall
clock and `emu-set-time` no-ops, so you get three near-identical frames of
whatever phase you happen to be working in. The tool forces the scene from C
with PREVIEW-tagged overrides, and restores `main.c` through **atexit and
signal handlers** — a plain `try/finally` does not survive the SIGTERM a
timeout sends, which is exactly how a forced build gets left behind and
shipped. It refuses to start if `main.c` already contains `PREVIEW`.

`04_rain` exists because the wet-afternoon state looks like neither the day nor
the dusk shot now that the shopfronts light under a grey sky. It is captured
per platform but is **not** in `make_store_assets`' `PICKS`: the 3-up banner is
sized for three emery faces at 1x, and NEAREST cannot shrink pixel art to fit a
fourth.

It also pins the **displayed clock** to the forced scene time. `draw_ui()`
reads the real wall clock, so otherwise the night shot is a dark street stamped
with whatever time the capture ran at — Pixel Mountain's shipped store images
show a moonlit lake at 08:31 for exactly this reason. Sunrise/sunset are pinned
too, so the sun's position on the arc does not depend on whether the phone JS
answered before the shutter.

The **date** is pinned too (`DATE`), because it decides the holiday dressing and
the vehicles as well as the status row. Before that, a run on Labor Day weekend
put bunting on the whole listing.

Each frame is validated before being accepted: right dimensions, at least ten
distinct colours, and the dark status plate actually present. A dead emulator
screen is a uniform grey that sails past any single "is there grey here?" test.

## Tests

    python3 tests/test_time_logic.py     # exits non-zero on failure

The screenshot sweep can only show that the winter *artwork* is right; it says
nothing about the code deciding when winter is, because the emulator's clock
cannot be moved. This suite lifts the real date/time functions out of `main.c`
by brace matching — never retyped, or it would only be testing the
transcription — compiles them with the host gcc, and macro-replaces `time()`
with a settable global so the clock can be driven anywhere.

Covered: the three lighting gates above (including the invariant that the flats
stay dark right through a wet afternoon and through a dusk that has begun but
not yet reached sunset — the thing widening `is_dark_now()` could most easily
have broken), `shop_is_open` on both edges of a trading day, the overnight
stagger, `update_season` (1st, 15th and last day of all twelve months, leap and
common years, in a DST timezone), `compute_sky_phase` (window edges and
totality over all 1440 minutes), `minute_in_window` and `arc_frac1000` across
the midnight wrap, `parse_hhmm_to_minutes` (including the malformed inputs that
once produced minute 6039), and `moon_age_frac1000` against its own epoch,
including a pre-2000 date for the negative-modulo branch.

The suite has been mutation-tested: shifting a season boundary by one month,
dropping the midnight-wrap branch, removing the parse range check, removing the
negative-modulo fix, moving the dawn window, making dusk stop counting as dark,
dropping snow from `is_gloomy`, dropping the weather term from
`lights_wanted`, anchoring the flats on the light level instead of on sunset,
and moving the cafe's opening time are each caught. If you extend
it, break the thing on purpose once and confirm it fails.

**Known limitation**, documented in the test but deliberately not asserted: the
dawn/dusk windows do not wrap midnight, so a sunrise within 30 minutes of
midnight mislabels a short stretch as night. It needs roughly 66° latitude to
bite and never yields an invalid phase. The function is inherited verbatim from
Pixel City and Pixel Mountain, so fixing it here alone would fork the family.

Screenshot colours also shift by a level or so through the emulator's capture,
so judge palette questions against `mockups/shots/`, not against a screenshot.

# Pixel Town — scene mock-ups

Three candidate scenes for a small-downtown watchface in the Pixel City /
Pixel Mountain family, rendered before any watch code exists. Everything is
drawn at emery's real 200x228 and snapped to Pebble's 64-colour palette (4
levels per channel), and the sky band colours are lifted verbatim from
`pixel-city/src/c/main.c get_sky_colors()` — so these are honest previews
rather than illustrations.

    python3 render.py          # -> shots/*.png and shots/_compare.png

- `canvas.py` — palette, canvas, sky/sun/moon/stars/clouds, chrome, dither
- `font.py`   — 3x5 variable-width pixel font, for shop signage
- `scenes.py` — the three candidate scenes
- `render.py` — each scene x day/dusk/night, plus the comparison sheet

## The three candidates

**A — Main Street row.** Flat elevation of five storefronts: bakery, hardware,
cafe, books, market. Stepped cornices, striped awnings, a church steeple and
water tower behind, cars at the kerb. The safest of the three and the one
closest to pixel-city's existing language.

**B — Courthouse Square.** Greek Revival courthouse with a working analog dial
on the cupola, flanked by a post office and a bank, park lawn in the
foreground with a bandstand, benches and a war memorial. The dial is set to
the same time the digital chrome shows.

**C — Down the Street.** One-point perspective looking along Main at the
courthouse at the far end. Genuinely different from the other two rather than
a third elevation — the reason to run a comparison at all.

## Layout

The chrome uses pixel-mountain's "vista" layout: clock at the top edge, sun
times along the bottom, handing the middle of the screen back to the scene.
`draw_chrome(..., layout='city')` renders pixel-city's positions instead.

## Traps these mock-ups hit, worth remembering in the C port

- **Storefront bands must be measured up from the sidewalk, not down from the
  roof.** Roof height varies per building and the ground floor does not. The
  first pass derived the sign band from the roof line and it grew to 60px
  tall, swallowing the upper-storey windows whole.
- **Signage needs real letterforms.** Faking it with evenly spaced dots gave
  every storefront the same meaningless barcode. A 3x5 font fits a six-letter
  word in a 34px shop and is the single biggest difference between "coloured
  slabs" and "a town".
- **A portico is light columns on a dark recess, never the reverse.** Drawn as
  dark columns on the light body tone it comes out as prison bars.
- **A pediment needs a rise of at least ~0.65 of its half-width.** At 104px
  wide and 12px tall the courthouse gable stopped reading as a roof and read
  as a pair of wings — the whole building looked like an aeroplane.
- **The digital clock owns y=18..64 dead centre.** A tall spire either
  disappears behind it or pushes the analog dial down into the pediment.
  Capping the tower at y=58 works because that band is where the clock's
  colon sits, which is mostly empty.
- **Street furniture and signage compete for the same 30px, and signage
  wins.** Full-height lampposts land their globes squarely on the sign
  boards. In A the posts stand on the seams *between* storefronts; in C the
  stations are picked to land them on the blank faces between the only two
  signs wide enough to be legible. One stray globe was enough to turn DRUG
  into "UG" and CAFE into "CAFF".
- **In perspective, window bays must step geometrically in t, not evenly in
  x.** Even spacing across the face is the tell that a "perspective" scene is
  really a sheared rectangle. Similarly, per-building roof heights are what
  step the cornice line — a single global value drew both rooflines as one
  straight run to the vanishing point and the street read as a corridor.
- **Two rows of buildings from one station list is an exact mirror**, which no
  street has ever looked like. The giveaway was every cornice meeting its
  opposite number at precisely the same height.
- **A near wall in perspective is ~130px tall**, and one window band across it
  is a 34px sheet of glass — a curtain wall, not a storefront. Tall walls need
  two storeys of windows.
- **Flat-filled daytime glass reads as tile, not architecture.** Real glass
  reflects sky down to about the sash bar and goes dark below it.

## Holiday dressings (candidates)

    python3 render_holidays.py     # -> shots_holiday/*.png and _compare.png

Eight candidate holiday scenes, in `holidays.py`. Every one is the *same*
storefront row from `scenes.py` with decoration layered on top — no shop moves
and no facade is repainted — so these are honest previews of what the watch
would actually do, not bespoke illustrations.

| | when | mechanics needed |
|---|---|---|
| Valentine's | Feb 14 | decoration only |
| St Patrick's | Mar 17 | decoration only |
| Fourth of July | Jul 4 | decoration; fireworks after dark |
| Founder's Day | a summer weekend | decoration only |
| Halloween | all October | decoration; bats after dark |
| Thanksgiving | late November | decoration only |
| Christmas | all December | decoration; lit bulbs after dark |
| New Year | Dec 31 | decoration; fireworks after dark |

Five of the eight are pure decoration — a date test and some drawing. Only the
fireworks need anything new, and Pixel City already has that engine.

### Where decoration may go

    y  70..96    sky            fireworks, bats, a banner strung across
    y  96..120   cornice band   string lights, garland, swag bunting
    y 120..145   upper storey   bunting across the window heads
    y 148..160   SIGN BOARDS    nothing, ever
    y 162..168   awning
    y 169..189   display glass  wreaths, hearts, trees, cobwebs
    y 194..205   sidewalk       pumpkins, cornstalks, presents, a tree
    y 206..228   street         nothing — the sunrise/sunset row lives here

**The sign band is the hard rule**, and the first pass broke it immediately:
the per-shop motifs went at `GROUND_Y - 36`, which is y=158, and every shop
name came back with a wreath through it. They now hang in the display glass at
`MOTIF_Y`. The shop names are the only thing on this face that has to be
*read* — decoration goes above the board or below it, never on it.

### What the set is actually testing

The decorations divide into two kinds, and the comparison sheet puts them side
by side for that reason. Bunting, pennants, flags and pumpkins **read by
daylight** and go flat and grey after dark. String lights, jack-o'-lanterns and
fireworks **read because they are lit** and are nearly invisible at noon. A
holiday that only works in one of the two phases is only half-dressed, so the
strongest candidates carry something in both columns — Halloween has pennants
by day and lit faces plus bats by night; Christmas has wreaths and garland by
day and the whole cornice lit by night.

## Traffic (candidates)

    python3 render_vehicles.py     # -> shots_vehicles/

**64 variants from 23 sprites.** This is the street-level answer to Pixel
City's fly-bys — something crosses the frame every so often — and the mechanic
is identical: a crossing occupies one 5-minute window and the sprite steps
across on the existing minute tick, so it costs no extra timer and no battery.

Sprites use the fly-by character-row format, so a C port is transcription
rather than redrawing.

### Variants come from recolouring, not from more art

A sedan drawn eight times in eight colours is eight times the flash for one
silhouette. The civilian bodies instead carry `A`/`a` palette slots and a
`COLOURWAYS` table swaps them — one sprite, a two-entry palette, and the same
sedan is a different car each time it passes. Forty-one civilian variants cost
seven sprites.

Service vehicles are **not** recoloured. A green ambulance or a purple school
bus is worse than no variety at all, so those keep fixed art and earn their
variety from distinct silhouettes: pumper vs ladder truck, boom vs flatbed tow,
full vs short bus, cruiser vs sheriff SUV.

| tier | weight | |
|---|---|---|
| common | 240–160 | sedan, pickup, hatchback, wagon — 8 colourways each |
| | 140–90 | panel van, loaded pickup, mail truck, school bus |
| uncommon | 80–36 | box truck, police cruiser, tractor, sheriff SUV, short bus |
| rare | 30–10 | camper, ambulance, tow (boom), dump truck, tow (flatbed), fire pumper, fire ladder, ice cream truck |
| conditional | — | snow plough (winter), parade float (holiday, 3 themes) |

Several are gated to daylight rather than weighted down: the school bus, mail
truck and tractor do not run at 2am, and a bus that does is jarring rather than
rare.

The motorcycle was cut — at 14x7 it was closer to a coloured smudge than a
vehicle.

### The constraint that shaped all of it

**There is no spare lane.** On emery the sidewalk ends at y=205, the kerb is
y=206, and the sunrise/sunset row sits at y=204..224 — straight across the
road. Two things follow, and both cost a redraw to learn:

- **The baseline is `STREET_Y - 1`.** The first pass sat two pixels below the
  kerb and the chrome ate the bottom half of every sprite, wheels included.
- **Vehicles grow up, not down.** The second pass capped every sprite at 11
  rows to fit the clear strip, and the whole street came out as toy cars. Only
  the bottom edge is constrained: at the kerb a vehicle is in front of the
  shops, so it can stand against their glass. Cars are now 13 rows and trucks
  17-19, against a 21px shop door.
- **Traffic and parked cars cannot both have the street.** They compete for the
  same strip of kerb, so `scene_main_street(cv, phase, cars=N)` takes a count and
  the drive-by scenes drop to one or two parked cars. If this ships, the parked
  cars should move to the same baseline — in these mock-ups they are still at
  the old one, which is why the red car's wheels are clipped and the bus's are
  not.

### `check_roster()` — run before trusting the sheet

`vehicles.check_roster()` asserts that every entry listing colourways actually
has `A`/`a` slots, that no sprite exceeds 44x19, and that nothing has unused
slots. `render_vehicles.py` refuses to run if it fails.

It exists because the snow plough shipped through the first variant pass
labelled "grey" while rendering orange — it had no recolourable slots at all,
and reading the sheet did not catch it. Two things I *thought* were wrong on
that same sheet (a red tractor that looked orange, a short bus that looked
brown) turned out to be fine when probed. Judge the roster by the check, not by
squinting at a 64-cell grid.

## When the lights come on

    python3 render_night.py     # -> shots_night/_curve.png, _weather.png

Two sheets, because there are two axes. The **curve** is the overnight one: the
first pass lit windows on a binary "dark outside = everything on", so 03:00
looked exactly like 20:00, and a real small town is dark by midnight. The
**weather** sheet is 14:00 with every shop open, under each of the six skies.

Three gates, deliberately not the same test:

- **Display glass** — is it *dim*? Wall-clock trading hours, drawn whenever
  it is dusk, dawn or night, **or** raining/snowing/overcast by day. A shop
  trading under a grey sky with dark windows reads as shut.
- **Upper windows** — is the *sun* down? The flats above, on their own curve,
  anchored on sunset. They stay dark through a wet afternoon: nobody switches
  the bedroom light on because it is raining.
- **Lamp globes** — would a *photocell* trip? Dusk to dawn, plus a midday
  thunderstorm. Rain and overcast are not enough — streetlights burning over a
  merely grey afternoon is the tell of a face with no daylight state at all.

Dusk counts as dark for all three. The first version used a bare
`sunrise <= t <= sunset` window, which left the street unlit through the whole
half-hour of dusk ramp and then snapped everything on at once at sunset.

| | |
|---|---|
| 20:20 | sunset — cafe and market still trading, five flats lit |
| 21:00 | shops shut, glass goes dark, flats stay on |
| 22:45 | flats thinning — three |
| 00:30 | one light left, the flat over the cafe |
| 03:00 | dead of night — that one window and the streetlamps |
| 04:45 | the bakery, alone; bakers start in the dark |
| 06:15 | the cafe opens |

Trading hours are **wall-clock on purpose**. A cafe opens at six because that
is when cafes open, not because it is 50 minutes before sunrise — and in
December that distinction is over an hour.

The stagger matters as much as the curve. Flats going dark at one time reads as
a power cut, so each has its own off-minute, and the one over the cafe burns
until 03:00 so the small hours are not completely dead.

**What deliberately does not dim: the sign boards.** They stay lit through the
night, which a real high street would not do. The shop names are the only thing
on this face that has to be *read*, and dark boards at 03:00 cost the row its
identity — the same legibility rule that governs where holiday decoration may
go. The streetlamps stay on too, which at least is what municipal lighting
actually does.

All of this is in the shipped face as of 1.4.0, and `scenes.py` shares its
predicate names with `main.c` (`is_dark`, `is_gloomy`, `lights_wanted`) so the
two can be read side by side. The C side is asserted in
`tests/test_time_logic.py`; keep this sheet in step with it, or the mock-up
stops being a preview of what the watch draws.

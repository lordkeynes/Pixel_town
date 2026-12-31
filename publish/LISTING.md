# Pixel Town — App Store listing

Everything here is ready to upload. **Nothing has been published** — see
"How to publish" at the bottom; that step needs your login and your say-so.

## Facts

| Field | Value |
|---|---|
| Name | Pixel Town |
| Author | Keynes |
| Version | 1.7.0 |
| UUID | `a248a536-f3b1-4fa4-a6c8-ff3213e41c93` |
| Platforms | emery (Pebble Time 2 / Core Time 2, 200×228)<br>basalt (Pebble Time / Time Steel, 144×168)<br>gabbro (round, 260×260) |
| Type | Watchface |
| Capabilities | location, configurable |
| File | `publish/pixel-town-1.7.0.pbw` |

## Suggested category

**Daily** — an everyday watchface with weather and sun times.

## Short description (one-liner)

> One block of small-town Main Street, following your real sky — sun, moon
> phase, weather, sunrise/sunset, four seasons and nine holidays.

## Long description

> Pixel Town puts a block of Main Street on your watch: a bakery, a hardware
> store, a cafe, a bookshop and a market, each with its own width, roofline,
> cornice, painted sign and awning. Behind them a wooded ridge, a church
> steeple and the town water tower. In front, street trees, cast-iron
> lampposts, a hydrant, a mailbox and cars at the kerb.
>
> The sky moves with your actual sunrise and sunset. The sun climbs its real
> arc and drops behind the rooftops; the moon follows its own, showing
> tonight's true phase and staying away when it is below the horizon. Shop
> windows and lamp globes come on at dusk — one or two windows a building,
> never all of them, so the street looks lived in rather than switched on.
>
> Weather is drawn rather than written: cloud thickens with the real cover
> reported for your location, rain and snow fall, and the whole street goes to
> grey under an overcast — and the shops that are open switch their lights on
> under it, the way a high street does on a wet afternoon.
>
> The season moves the street trees through spring green, high summer, autumn
> colour and bare winter branches, and in winter lays snow along every cornice,
> across the sidewalk and over the ridge behind town.
>
> And Main Street decorates. Bunting and a heart in every window for
> Valentine's; flags and patriotic swags for Memorial Day, the Fourth and
> Labor Day, with fireworks over the rooftops on the Fourth; rainbow
> flags and pennants all June for Pride; pennants,
> cobwebs and lit jack-o'-lanterns through October, with bats after dark;
> cornstalks and gourds at Thanksgiving; lit cornice strings, garlanded
> lampposts, wreaths and a tree through December; and on New Year's Eve the
> lights stay up while fireworks go off over the street.
>
> The street keeps its own hours. Shop windows light when the shop is actually
> open — the bakery from half four, the cafe from six — and go dark when it
> shuts. The flats above go by the sun instead, staying lit into the evening
> and going out one by one, until by two in the morning a single window is
> still burning over the cafe. Cars
> come and go at the kerb through the day, and every so often something drives
> past: a pickup, the school bus, a tractor, once in a while the fire engine.
>
> Time, date, battery, temperature and sunrise/sunset are on screen at all
> times. Settings for units, 12/24-hour, ZIP code or GPS, which readouts to
> show, and whether to dress the street for holidays are on your phone.

## Assets

- `store/emery/`, `store/basalt/`, `store/gabbro/` — `01_day`, `02_night`,
  `03_dusk`, `04_rain` at each platform's native size, twelve captures in all
- `store/icon_48x48.png`, `icon_80x80.png`, `icon_144x144.png` — store icons,
  upscaled from the drawn 25×25 mark by the shared `tools/make_icons.py`
- `store/menu_icon_25x25.png` — the mark already embedded in the .pbw
- `store/preview.png` — day/night/dusk on emery
- `store/preview_platforms.png` — the day scene on all three builds
- `store/banner_720x320.png` — wide listing banner

Holiday scenes are not in the store screenshots — they only render on their own
dates. `tools/capture_store.py` can force any of them if you want one on the
listing, though the undecorated street is the better hero shot.

## Release notes

> **1.7.0** — Every car, truck and bus redrawn bigger and in more detail, at
> the right size for the shops, with headlights after dark. The holidays got
> some love too: bunting in all its colours, bats you can actually see,
> fireworks that change every minute, and window decorations no longer hidden
> behind the trees. Plus brick texture and glints on the shop glass.
> **1.6.0** — Main Street dresses for Pride all through June.
> **1.4.0** — The lights come on at dusk rather than at sunset, and the shops
> that are open light their windows under rain, snow and heavy overcast during
> the day. Streetlights stay on the sun, apart from a midday thunderstorm.
> Snowfall now dulls the town's colours the way rain and overcast already did.
> **1.3.0** — The town keeps its own hours: shop windows follow real trading
> hours and the flats above go dark one by one through the night. Parked cars
> now vary from a roster of 64 vehicles, and traffic passes along Main Street.
> **1.2.2** — Purpose-drawn app icons, replacing a crop of the night scene that
> was unreadable at 48px.
> **1.2.1** — Fixed Labor Day: when the holiday falls on Sep 1 or 2 its weekend
> opens in August, and the dressing was collapsing to a single day.
> **1.2.0** — Holiday dressing for eight holidays, behind a settings toggle.
> **1.1.1** — Overcast lid, ghost sign and winter ridge fixes found by a
> phase/season/weather sweep across all three platforms.
> **1.1.0** — Added basalt and gabbro, each with its own hand-tuned layout.
> **1.0.0** — First release, emery only.

## How to publish

Requires a browser sign-in, and it puts the watchface out publicly — so run it
yourself when you're ready:

```bash
cd path/to/pixel-town
pebble login          # one-time, opens a browser
pebble publish        # interactive: prompts for name, description, category, art
```

`pebble publish` rebuilds from source and re-runs the post-build step that
strips the source map, so the uploaded file stays free of build-machine paths.

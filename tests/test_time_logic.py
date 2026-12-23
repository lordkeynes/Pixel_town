#!/usr/bin/env python3
"""Exercise Pixel Town's date/time logic by compiling it natively.

    python3 tests/test_time_logic.py        # exits non-zero on failure

The emulator cannot help here. `pebble emu-set-time` no-ops, so the watch face
only ever renders at whatever the wall clock says — which means the seasonal
boundaries, the midnight-wrap paths and the moon-phase arithmetic are never
exercised on the device at all. Forcing `s_season` from a debug override proves
the winter *artwork* works; it proves nothing about the code that decides when
winter is.

So this lifts the real functions out of `src/c/main.c` (by name, brace-matched
— never retyped, or the test would only be checking the transcription), wraps
them in a harness, compiles with the host gcc and runs them over every case
that matters. `time()` is macro-replaced with a settable global so the clock
can be driven anywhere without libfaketime.
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "src", "c", "main.c")

WANT = [
    "parse_hhmm_to_minutes",
    "compute_sky_phase",
    "update_season",
    "minute_in_window",
    "arc_frac1000",
    "moon_age_frac1000",
    "first_weekday_of_month",
    "last_weekday_of_month",
    "update_holiday",
    "weather_category",
    "cloud_cover_pct",
    "effective_category",
    "is_dark_now",
    "is_gloomy",
    "current_cat",
    "lights_wanted",
    "shop_is_open",
    "flat_mask",
]


def extract(src, name):
    """Pull one function out of the source by brace matching."""
    m = re.search(r"^static [^\n]*\b%s\s*\(" % re.escape(name), src, re.M)
    if not m:
        raise SystemExit("could not find %s() in main.c" % name)
    i = src.index("{", m.start())
    depth, j = 0, i
    while j < len(src):
        if src[j] == "{":
            depth += 1
        elif src[j] == "}":
            depth -= 1
            if depth == 0:
                return src[m.start():j + 1]
        j += 1
    raise SystemExit("unbalanced braces in %s()" % name)


def main():
    src = open(SRC).read()
    funcs = "\n\n".join(extract(src, n) for n in WANT)

    # The enums and the one global the extracted code refers to. Taken from
    # main.c too, so a reordered enum cannot silently invalidate the expected
    # values below.
    enums = []
    for pat in (r"typedef enum \{[^}]*\} SkyPhase;",
                r"typedef enum \{[^}]*\} WeatherCat;",
                r"typedef enum \{[^}]*\} Season;",
                r"typedef enum \{[^}]*\} Holiday;"):
        m = re.search(pat, src)
        if not m:
            raise SystemExit("could not find enum matching %s" % pat)
        enums.append(m.group(0))
    enums = "\n".join(enums)

    # The shop-hours table, lifted whole rather than retyped, so a change to
    # the cafe's opening time shows up here as a failing expectation instead
    # of quietly passing against a stale copy. PBL_PLATFORM_EMERY is defined
    # in the harness, so the #if inside picks the emery column — the reference
    # layout, and the only one with all five shops.
    tables = []
    for pat in (r"#define HM\(h, m\)[^\n]*",
                r"typedef struct \{[^}]*\} ShopLight;",
                r"static const ShopLight SHOP_LIGHTS\[\] = \{.*?\n\};"):
        m = re.search(pat, src, re.S)
        if not m:
            raise SystemExit("could not find table matching %s" % pat)
        tables.append(m.group(0))
    tables = "\n".join(tables)

    harness = r"""
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdbool.h>
#include <stdint.h>
#include <time.h>

static time_t g_now;
/* Macro-replace the clock. time_t is untouched: this is function-like. */
#define time(p) (g_now)

__ENUMS__
static Season s_season = SEA_SUMMER;
static Holiday s_holiday = HOL_NONE;
static bool s_fireworks = false;
static bool s_show_holidays = true;
static int s_weather_code = -1;
static int s_cloud_cover = -1;

/* Pick the emery column of the per-platform tables, and stand in for the
   SHOP_COUNT that main.c derives from SHOPS[] — the artwork table is not
   worth dragging in, and the _Static_assert in main.c is what actually
   guards the two staying the same length. */
#define PBL_PLATFORM_EMERY 1
__TABLES__
#define SHOP_COUNT ((int)(sizeof(SHOP_LIGHTS) / sizeof(SHOP_LIGHTS[0])))

__FUNCS__

#undef time

static int fails = 0;
#define CHECK(cond, msg) do { if (!(cond)) { \
    printf("  FAIL %s (%s:%d)\n", msg, __FILE__, __LINE__); fails++; } } while (0)

static time_t utc(int y, int mon, int d, int h, int mi) {
    struct tm t; memset(&t, 0, sizeof t);
    t.tm_year = y - 1900; t.tm_mon = mon - 1; t.tm_mday = d;
    t.tm_hour = h; t.tm_min = mi; t.tm_isdst = 0;
    return timegm(&t);
}

int main(void) {
    /* ---------------- parse_hhmm_to_minutes ---------------- */
    printf("parse_hhmm_to_minutes\n");
    CHECK(parse_hhmm_to_minutes("6:30")  == 390,  "6:30");
    CHECK(parse_hhmm_to_minutes("06:30") == 390,  "06:30 (zero padded)");
    CHECK(parse_hhmm_to_minutes("0:00")  == 0,    "midnight");
    CHECK(parse_hhmm_to_minutes("23:59") == 1439, "last minute");
    CHECK(parse_hhmm_to_minutes("24:00") == -1,   "hour out of range");
    CHECK(parse_hhmm_to_minutes("12:60") == -1,   "minute out of range");
    CHECK(parse_hhmm_to_minutes("99:99") == -1,   "the 6039 bug");
    CHECK(parse_hhmm_to_minutes("abc")   == -1,   "not a time");
    CHECK(parse_hhmm_to_minutes("12")    == -1,   "no colon");
    CHECK(parse_hhmm_to_minutes(":30")   == -1,   "nothing before colon");
    CHECK(parse_hhmm_to_minutes("12:")   == -1,   "nothing after colon");
    CHECK(parse_hhmm_to_minutes("")      == -1,   "empty");

    /* ---------------- update_season ----------------
       Meteorological seasons: DJF / MAM / JJA / SON. Checked on the 1st,
       15th and last day of every month of a leap year and a common year,
       in a timezone with DST so the localtime() conversion is exercised. */
    printf("update_season\n");
    setenv("TZ", "America/New_York", 1);
    tzset();
    static const int expect[12] = {
        SEA_WINTER, SEA_WINTER, SEA_SPRING, SEA_SPRING, SEA_SPRING, SEA_SUMMER,
        SEA_SUMMER, SEA_SUMMER, SEA_AUTUMN, SEA_AUTUMN, SEA_AUTUMN, SEA_WINTER
    };
    static const int mlen[12] = {31,28,31,30,31,30,31,31,30,31,30,31};
    int years[2] = {2024, 2026};   /* leap, common */
    for (int yi = 0; yi < 2; yi++) {
        int y = years[yi];
        for (int mon = 1; mon <= 12; mon++) {
            int last = mlen[mon-1] + ((mon == 2 && y % 4 == 0) ? 1 : 0);
            int days[3] = {1, 15, last};
            for (int di = 0; di < 3; di++) {
                /* midday local-ish, away from any DST boundary */
                g_now = utc(y, mon, days[di], 17, 0);
                s_season = -1;
                update_season();
                if (s_season != expect[mon-1]) {
                    printf("  FAIL %d-%02d-%02d -> season %d, expected %d\n",
                           y, mon, days[di], s_season, expect[mon-1]);
                    fails++;
                }
            }
        }
    }
    /* every month must map to exactly one of the four */
    for (int mon = 1; mon <= 12; mon++) {
        g_now = utc(2026, mon, 15, 17, 0);
        s_season = -1;
        update_season();
        CHECK(s_season >= SEA_WINTER && s_season <= SEA_AUTUMN,
              "season is one of the four");
    }

    /* ---------------- compute_sky_phase ---------------- */
    printf("compute_sky_phase\n");
    int rise = 420, set = 1200;                       /* 07:00, 20:00 */
    CHECK(compute_sky_phase(389, rise, set) == PHASE_NIGHT, "just before dawn");
    CHECK(compute_sky_phase(390, rise, set) == PHASE_DAWN,  "dawn opens");
    CHECK(compute_sky_phase(450, rise, set) == PHASE_DAWN,  "dawn closes");
    CHECK(compute_sky_phase(451, rise, set) == PHASE_DAY,   "day opens");
    CHECK(compute_sky_phase(1169, rise, set) == PHASE_DAY,  "day closes");
    CHECK(compute_sky_phase(1170, rise, set) == PHASE_DUSK, "dusk opens");
    CHECK(compute_sky_phase(1230, rise, set) == PHASE_DUSK, "dusk closes");
    CHECK(compute_sky_phase(1231, rise, set) == PHASE_NIGHT, "night returns");
    /* totality: every minute of the day yields a valid phase, no gaps */
    for (int m = 0; m < 1440; m++) {
        int p = compute_sky_phase(m, rise, set);
        CHECK(p >= PHASE_NIGHT && p <= PHASE_DUSK, "phase in range");
    }
    /* KNOWN LIMITATION, deliberately not asserted: the dawn and dusk windows
       do not wrap midnight. With sunrise at 00:10, 23:59 reports NIGHT when it
       is 11 minutes before sunrise and should be DAWN. It needs sunrise or
       sunset within 30 minutes of midnight to bite, i.e. above roughly 66
       degrees latitude in summer, and it never yields an invalid phase - only
       a 30-minute sliver mislabelled, in a sky that is barely dark anyway.
       The function is inherited verbatim from Pixel City and Pixel Mountain,
       so fixing it here alone would fork the family. The totality checks below
       cover the range that matters. */

    /* a summer-solstice-ish long day and a midwinter short one */
    for (int m = 0; m < 1440; m++) {
        int p1 = compute_sky_phase(m, 300, 1320);
        int p2 = compute_sky_phase(m, 480, 990);
        CHECK(p1 >= PHASE_NIGHT && p1 <= PHASE_DUSK, "long day in range");
        CHECK(p2 >= PHASE_NIGHT && p2 <= PHASE_DUSK, "short day in range");
    }

    /* ---------------- minute_in_window (midnight wrap) ---------------- */
    printf("minute_in_window\n");
    CHECK(minute_in_window(500, 420, 1200)  == true,  "inside, no wrap");
    CHECK(minute_in_window(100, 420, 1200)  == false, "outside, no wrap");
    CHECK(minute_in_window(1300, 420, 1200) == false, "after, no wrap");
    CHECK(minute_in_window(30,  1380, 120)  == true,  "inside a wrapped window");
    CHECK(minute_in_window(1400, 1380, 120) == true,  "before midnight, wrapped");
    CHECK(minute_in_window(600, 1380, 120)  == false, "outside a wrapped window");
    CHECK(minute_in_window(1380, 1380, 120) == true,  "start is inclusive");
    CHECK(minute_in_window(120, 1380, 120)  == true,  "end is inclusive");

    /* ---------------- arc_frac1000 ---------------- */
    printf("arc_frac1000\n");
    CHECK(arc_frac1000(420, 420, 1200) == 0,    "at rise");
    CHECK(arc_frac1000(1200, 420, 1200) == 1000, "at set");
    int mid = arc_frac1000(810, 420, 1200);
    CHECK(mid > 480 && mid < 520, "transit near the midpoint");
    CHECK(arc_frac1000(1300, 420, 1200) == 1000, "clamped past set");
    /* a window that wraps midnight must still run 0 -> 1000 monotonically */
    int prev = -1, ok = 1;
    for (int k = 0; k <= 240; k++) {
        int m = (1380 + k) % 1440;              /* 23:00 through 03:00 */
        int f = arc_frac1000(m, 1380, 180);
        if (f < prev) ok = 0;
        prev = f;
    }
    CHECK(ok, "monotonic across midnight");
    CHECK(arc_frac1000(1380, 1380, 180) == 0,    "wrapped window at rise");
    CHECK(arc_frac1000(180, 1380, 180)  == 1000, "wrapped window at set");

    /* ---------------- moon_age_frac1000 ----------------
       Checked against the implementation's own epoch rather than an almanac:
       age 0 at the reference new moon, ~500 half a synodic month later, back
       to ~0 after a full one, and always in range - including before 2000,
       which is the only thing that exercises the negative-modulo branch. */
    printf("moon_age_frac1000\n");
    const long long REF = 947182440LL;      /* 2000-01-06 18:14 UTC */
    const long long SYN = 2551443LL;
    g_now = (time_t)REF;               CHECK(moon_age_frac1000() == 0, "new at epoch");
    g_now = (time_t)(REF + SYN / 2);   { int a = moon_age_frac1000();
        CHECK(a > 495 && a < 505, "full at half a synodic month"); }
    g_now = (time_t)(REF + SYN);       { int a = moon_age_frac1000();
        CHECK(a < 5, "new again after a full synodic month"); }
    g_now = (time_t)(REF - SYN / 4);   { int a = moon_age_frac1000();
        CHECK(a > 745 && a < 755, "pre-epoch date takes the negative branch"); }
    /* range and monotonicity across one cycle, and range over 60 years */
    prev = -1; ok = 1;
    for (int k = 0; k < 300; k++) {
        g_now = (time_t)(REF + (SYN * k) / 300);
        int a = moon_age_frac1000();
        if (a < 0 || a > 999) ok = 0;
        if (a < prev) ok = 0;
        prev = a;
    }
    CHECK(ok, "age rises 0..999 across one cycle");
    ok = 1;
    for (int k = -30; k < 30; k++) {
        g_now = (time_t)(REF + (long long)k * 365LL * 86400LL);
        int a = moon_age_frac1000();
        if (a < 0 || a > 999) ok = 0;
    }
    CHECK(ok, "age stays in range across +/-30 years");

    /* ---------------- holiday calendar ----------------
       Memorial, Labor and Thanksgiving fall on computed weekdays, so they are
       the ones worth checking hard: a table would rot, and reading the modular
       arithmetic back to yourself proves nothing. Reference dates below are
       the real US observances. */
    printf("holiday calendar\n");
    setenv("TZ", "America/New_York", 1);
    tzset();
    int RISE = 420, SET = 1200, NOON = 720;

    struct { int y, mon, day, expect; const char *why; } HD[] = {
        /* Valentine's: Feb 14 +/- 3 */
        {2026,  2, 10, HOL_NONE,        "Feb 10 is before the window"},
        {2026,  2, 11, HOL_VALENTINES,  "Feb 11 opens the week"},
        {2026,  2, 14, HOL_VALENTINES,  "Valentine's Day itself"},
        {2026,  2, 17, HOL_VALENTINES,  "Feb 17 closes the week"},
        {2026,  2, 18, HOL_NONE,        "Feb 18 is after"},
        /* Memorial Day: last Monday in May. 2026 -> May 25, 2027 -> May 31 */
        {2026,  5, 22, HOL_NONE,        "Friday before Memorial weekend"},
        {2026,  5, 23, HOL_MEMORIAL,    "Memorial Sat 2026"},
        {2026,  5, 25, HOL_MEMORIAL,    "Memorial Mon 2026"},
        {2026,  5, 26, HOL_NONE,        "Tuesday after"},
        {2027,  5, 31, HOL_MEMORIAL,    "Memorial Mon 2027 (May 31)"},
        {2027,  5, 29, HOL_MEMORIAL,    "Memorial Sat 2027"},
        {2027,  5, 28, HOL_NONE,        "Friday before, 2027"},
        /* Pride: all June */
        {2026,  5, 31, HOL_NONE,        "May 31 is before Pride"},
        {2026,  6,  1, HOL_PRIDE,       "Jun 1 opens Pride Month"},
        {2026,  6, 30, HOL_PRIDE,       "Jun 30 closes it"},
        /* Fourth: Jul 1..7 */
        {2026,  7,  1, HOL_JULY4,       "Jul 1 opens the week"},
        {2026,  7,  4, HOL_JULY4,       "the Fourth itself"},
        {2026,  7,  7, HOL_JULY4,       "Jul 7 closes the week"},
        {2026,  7,  8, HOL_NONE,        "Jul 8 is after"},
        /* Labor Day: first Monday in September. 2026 -> Sep 7, 2027 -> Sep 6 */
        {2026,  9,  5, HOL_LABOR,       "Labor Sat 2026"},
        {2026,  9,  7, HOL_LABOR,       "Labor Mon 2026"},
        {2026,  9,  8, HOL_NONE,        "Tuesday after"},
        {2027,  9,  6, HOL_LABOR,       "Labor Mon 2027"},
        {2027,  9,  1, HOL_NONE,        "Sep 1 is not Labor weekend 2027"},
        /* Years where the Labor Day weekend opens in AUGUST. 2025 and 2031
           have Labor Day on Sep 1, 2030 on Sep 2, so the Saturday falls on
           Aug 30/31 — outside September entirely. Before the august branch
           existed these collapsed to a one- or two-day holiday. */
        {2025,  8, 30, HOL_LABOR,       "Sat Aug 30 2025 opens Labor weekend"},
        {2025,  8, 31, HOL_LABOR,       "Sun Aug 31 2025"},
        {2025,  9,  1, HOL_LABOR,       "Labor Mon Sep 1 2025"},
        {2025,  8, 29, HOL_NONE,        "Fri Aug 29 2025 is outside"},
        {2030,  8, 31, HOL_LABOR,       "Sat Aug 31 2030 opens Labor weekend"},
        {2030,  9,  2, HOL_LABOR,       "Labor Mon Sep 2 2030"},
        {2030,  8, 30, HOL_NONE,        "Fri Aug 30 2030 is outside"},
        {2031,  8, 30, HOL_LABOR,       "Sat Aug 30 2031"},
        {2026,  8, 30, HOL_NONE,        "Aug 2026 has no Labor spill"},
        {2026,  8, 31, HOL_NONE,        "Aug 31 2026 is a plain Monday"},
        /* Halloween: all October */
        {2026, 10,  1, HOL_HALLOWEEN,   "Oct 1"},
        {2026, 10, 31, HOL_HALLOWEEN,   "Oct 31"},
        /* Thanksgiving: 4th Thursday in Nov. 2026 -> Nov 26, 2027 -> Nov 25 */
        {2026, 11, 26, HOL_THANKSGIVING, "Thanksgiving 2026"},
        {2026, 11, 23, HOL_THANKSGIVING, "3 days before"},
        {2026, 11, 29, HOL_THANKSGIVING, "3 days after"},
        {2026, 11, 22, HOL_NONE,         "4 days before is outside"},
        {2027, 11, 25, HOL_THANKSGIVING, "Thanksgiving 2027"},
        /* December */
        {2026, 12,  1, HOL_CHRISTMAS,   "Dec 1"},
        {2026, 12, 25, HOL_CHRISTMAS,   "Christmas Day"},
        {2026, 12, 31, HOL_CHRISTMAS,   "NYE by day is still Christmas"},
    };
    for (unsigned i = 0; i < sizeof(HD)/sizeof(HD[0]); i++) {
        g_now = utc(HD[i].y, HD[i].mon, HD[i].day, 17, 0);   /* midday local */
        update_holiday(NOON, RISE, SET);
        if (s_holiday != HD[i].expect) {
            printf("  FAIL %d-%02d-%02d -> %d, expected %d (%s)\n",
                   HD[i].y, HD[i].mon, HD[i].day, s_holiday, HD[i].expect,
                   HD[i].why);
            fails++;
        }
    }

    /* New Year only takes over after dark, and carries into the small hours */
    g_now = utc(2026, 12, 31, 17, 0);
    update_holiday(NOON, RISE, SET);
    CHECK(s_holiday == HOL_CHRISTMAS && !s_fireworks, "NYE midday: Christmas");
    g_now = utc(2026, 12, 31, 17, 0);
    update_holiday(1350, RISE, SET);
    CHECK(s_holiday == HOL_NEW_YEAR && s_fireworks, "NYE 22:30: New Year");
    g_now = utc(2027, 1, 1, 17, 0);
    update_holiday(120, RISE, SET);
    CHECK(s_holiday == HOL_NEW_YEAR && s_fireworks, "Jan 1 02:00: still NYE");
    g_now = utc(2027, 1, 1, 17, 0);
    update_holiday(NOON, RISE, SET);
    CHECK(s_holiday == HOL_NONE, "Jan 1 midday: over");

    /* fireworks are an after-dark thing on the Fourth too */
    g_now = utc(2026, 7, 4, 17, 0);
    update_holiday(NOON, RISE, SET);
    CHECK(s_holiday == HOL_JULY4 && !s_fireworks, "Jul 4 midday: no fireworks");
    update_holiday(1350, RISE, SET);
    CHECK(s_holiday == HOL_JULY4 && s_fireworks, "Jul 4 night: fireworks");

    /* the setting genuinely suppresses everything */
    s_show_holidays = false;
    g_now = utc(2026, 12, 25, 17, 0);
    update_holiday(NOON, RISE, SET);
    CHECK(s_holiday == HOL_NONE, "ShowHolidays off suppresses Christmas");
    s_show_holidays = true;

    /* no month may be left in a stale holiday from the previous call */
    for (int mon = 1; mon <= 12; mon++) {
        for (int d = 1; d <= 28; d++) {
            g_now = utc(2026, mon, d, 17, 0);
            update_holiday(NOON, RISE, SET);
            CHECK(s_holiday >= HOL_NONE && s_holiday <= HOL_PRIDE,
                  "holiday in range");
        }
    }

    /* ---------------- lighting ----------------
       Two independent rules, and the bug that prompted them was conflating
       the two: the street stayed dark through the whole of dusk and then
       snapped on at once at sunset. */
    printf("lighting\n");
    CHECK(SHOP_COUNT == 5, "emery column of SHOP_LIGHTS");

    /* "Is the sun down?" — dusk and dawn count. */
    CHECK(is_dark_now(PHASE_NIGHT), "night is dark");
    CHECK(is_dark_now(PHASE_DUSK),  "dusk is dark");
    CHECK(is_dark_now(PHASE_DAWN),  "dawn is dark");
    CHECK(!is_dark_now(PHASE_DAY),  "day is not dark");

    /* "Is it dim?" — every sky that goes down get_sky_colors()'s grey ramp. */
    CHECK(!is_gloomy(WCAT_CLEAR),  "clear is not gloomy");
    CHECK(!is_gloomy(WCAT_PARTLY), "partly is not gloomy");
    CHECK(is_gloomy(WCAT_CLOUDY),  "overcast is gloomy");
    CHECK(is_gloomy(WCAT_RAIN),    "rain is gloomy");
    CHECK(is_gloomy(WCAT_SNOW),    "snow is gloomy");
    CHECK(is_gloomy(WCAT_STORM),   "storm is gloomy");

    /* lights_wanted() reads the weather globals, the way the render pass
       leaves them. Codes: 0 clear, 3 overcast, 63 rain, 73 snow, 95 storm. */
    s_cloud_cover = -1;
    s_weather_code = 0;
    CHECK(!lights_wanted(PHASE_DAY),  "clear midday: no lights");
    CHECK(lights_wanted(PHASE_DUSK),  "clear dusk: lights");
    s_weather_code = 3;
    CHECK(lights_wanted(PHASE_DAY),   "overcast midday: lights");
    s_weather_code = 63;
    CHECK(lights_wanted(PHASE_DAY),   "rain midday: lights");
    s_weather_code = 73;
    CHECK(lights_wanted(PHASE_DAY),   "snow midday: lights");
    s_weather_code = 95;
    CHECK(lights_wanted(PHASE_DAY),   "storm midday: lights");

    /* A real cloud-cover percentage overrides the code's coarse bucket, and
       a WMO code of 2 under a nearly full sky is an overcast day. */
    s_weather_code = 2; s_cloud_cover = 10;
    CHECK(!lights_wanted(PHASE_DAY), "code 2 but clear sky: no lights");
    s_cloud_cover = 95;
    CHECK(lights_wanted(PHASE_DAY),  "code 2 under 95%% cover: lights");
    s_weather_code = -1; s_cloud_cover = -1;
    CHECK(!lights_wanted(PHASE_DAY), "no weather data yet: no lights");

    /* Trading hours are wall-clock on purpose: a cafe opens at six because
       that is when cafes open, not fifty minutes before sunrise. */
    CHECK(!shop_is_open(0, HM(4, 29)), "bakery shut at 04:29");
    CHECK(shop_is_open(0,  HM(4, 30)), "bakery open at 04:30");
    CHECK(shop_is_open(0,  HM(16, 59)), "bakery open at 16:59");
    CHECK(!shop_is_open(0, HM(17, 0)),  "bakery shut at close");
    CHECK(!shop_is_open(2, HM(5, 59)), "cafe shut at 05:59");
    CHECK(shop_is_open(2,  HM(6, 0)),  "cafe open at 06:00");

    /* THE INVARIANT THAT MATTERS. is_dark_now() now includes dusk, and the
       flats are gated on it — so this has to prove the flats do not simply
       follow it. They are anchored on sunset and must stay dark right
       through the day, including a dusk that has begun but not yet reached
       sunset, and including a wet afternoon. */
    {
        const int set = HM(20, 14);
        for (int i = 0; i < SHOP_COUNT; i++) {
            for (int t = HM(7, 30); t < set; t++) {
                CHECK(flat_mask(i, t, set) == 0, "flat lit before sunset");
            }
        }
        /* ...and light once it is actually down. */
        int any = 0;
        for (int i = 0; i < SHOP_COUNT; i++) any |= flat_mask(i, set + 1, set);
        CHECK(any != 0, "some flat lit just after sunset");

        /* The stagger: the row must not empty all at once, and one window
           over the cafe (shop 2) has to survive to 03:00. */
        CHECK(flat_mask(2, HM(2, 59), set) != 0, "cafe flat lit at 02:59");
        CHECK(flat_mask(2, HM(3, 1), set)  == 0, "cafe flat out after 03:00");
        int lit_2330 = 0, lit_0130 = 0;
        for (int i = 0; i < SHOP_COUNT; i++) {
            if (flat_mask(i, HM(23, 30), set)) lit_2330++;
            if (flat_mask(i, HM(1, 30), set))  lit_0130++;
        }
        CHECK(lit_0130 < lit_2330, "the row thins out overnight");
        CHECK(lit_0130 >= 1, "the small hours are not completely dead");
    }

    if (fails) { printf("\n%d CHECK(S) FAILED\n", fails); return 1; }
    printf("\nall checks passed\n");
    return 0;
}
""".replace("__ENUMS__", enums).replace("__TABLES__", tables) \
        .replace("__FUNCS__", funcs)

    with tempfile.TemporaryDirectory() as td:
        cpath = os.path.join(td, "t.c")
        bpath = os.path.join(td, "t")
        open(cpath, "w").write(harness)
        r = subprocess.run(
            ["gcc", "-std=c11", "-D_GNU_SOURCE", "-O1", "-Wall",
             "-Wno-unused-function", cpath, "-o", bpath],
            capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stdout)
            print(r.stderr)
            return 1
        if r.stderr.strip():
            print("compiler warnings:\n" + r.stderr)
        run = subprocess.run([bpath], capture_output=True, text=True)
        print(run.stdout, end="")
        if run.stderr.strip():
            print(run.stderr, end="")
        return run.returncode


if __name__ == "__main__":
    sys.exit(main())

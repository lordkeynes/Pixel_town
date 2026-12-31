/**
 * Pixel Town — a pixel-art small-downtown watchface.
 *
 * Sibling to Pixel City, Pixel Farm and Pixel Mountain, built on the same
 * bones: a full-screen scene whose sky, sun/moon arc, stars and weather
 * overlay all react to the time of day, real sunrise/sunset (Open-Meteo) and
 * current conditions, with time, battery, sun times and weather on top.
 *
 * What fills the frame is one block of Main Street, drawn as a flat elevation:
 * five storefronts — bakery, hardware, cafe, books, market — each with its own
 * width, cornice style, brick or clapboard colour, painted sign board and
 * awning. Behind them a wooded ridge, a church steeple and the town water
 * tower; in front, street trees, cast-iron lampposts, a hydrant, a mailbox and
 * cars at the kerb. Shop windows light up after dark, one or two per building
 * rather than all of them.
 *
 * The season moves the street trees through spring green, summer, autumn
 * colour and bare winter branches, and in winter lays snow along every cornice
 * and across the sidewalk.
 *
 * Battery-efficient: redraws only on MINUTE_UNIT ticks; weather refreshes
 * every 30 minutes via PebbleKit JS (src/pkjs/index.js).
 */

#include <pebble.h>
#include <string.h>


// ============================================================================
// STATE
// ============================================================================


static Window *s_main_window;
static Layer *s_canvas_layer;

static int s_battery_level = 100;

static int s_temperature = 0;
static char s_conditions[16] = "--";
static int s_weather_code = -1;   // -1 = no data yet -> render as clear
static int s_cloud_cover = -1;    // 0..100 from the phone; -1 = unknown
static bool s_have_weather = false;

static char s_sunrise_str[6] = "6:30";
static char s_sunset_str[6] = "19:30";
static int s_sunrise_min = 390;   // 6:30, fallback until phone data arrives
static int s_sunset_min = 1170;   // 19:30

static int s_frame = 0;           // increments each minute, drives cloud drift

// ---- User settings (edited on the phone via Clay, persisted on the watch) --
#define PKEY_TEMP_UNIT     1
#define PKEY_TIME_FORMAT   2
#define PKEY_SHOW_BATTERY  3
#define PKEY_SHOW_SUNTIMES 4
#define PKEY_SHOW_WEATHER  5
#define PKEY_SHOW_HOLIDAYS 6
// Last known weather/sun times. Persisted so returning from the launcher —
// which relaunches the watchface — redraws the scene it was already showing.
#define PKEY_TEMPERATURE   10
#define PKEY_CONDITIONS    11
#define PKEY_WEATHER_CODE  12
#define PKEY_HAVE_WEATHER  13
#define PKEY_SUNRISE       14
#define PKEY_SUNSET        15
#define PKEY_CLOUD_COVER   16

static int s_temp_unit = 1;        // 0 = Celsius, 1 = Fahrenheit
static int s_time_format = 0;      // 0 = follow watch, 1 = 12-hour, 2 = 24-hour
static bool s_show_battery = true;
static bool s_show_suntimes = true;
static bool s_show_weather = true;
static bool s_show_holidays = true;

static void load_settings(void) {
    if (persist_exists(PKEY_TEMP_UNIT))     s_temp_unit = persist_read_int(PKEY_TEMP_UNIT);
    if (persist_exists(PKEY_TIME_FORMAT))   s_time_format = persist_read_int(PKEY_TIME_FORMAT);
    if (persist_exists(PKEY_SHOW_BATTERY))  s_show_battery = persist_read_bool(PKEY_SHOW_BATTERY);
    if (persist_exists(PKEY_SHOW_SUNTIMES)) s_show_suntimes = persist_read_bool(PKEY_SHOW_SUNTIMES);
    if (persist_exists(PKEY_SHOW_WEATHER))  s_show_weather = persist_read_bool(PKEY_SHOW_WEATHER);
    if (persist_exists(PKEY_SHOW_HOLIDAYS)) s_show_holidays = persist_read_bool(PKEY_SHOW_HOLIDAYS);
}

static void save_settings(void) {
    persist_write_int(PKEY_TEMP_UNIT, s_temp_unit);
    persist_write_int(PKEY_TIME_FORMAT, s_time_format);
    persist_write_bool(PKEY_SHOW_BATTERY, s_show_battery);
    persist_write_bool(PKEY_SHOW_SUNTIMES, s_show_suntimes);
    persist_write_bool(PKEY_SHOW_WEATHER, s_show_weather);
    persist_write_bool(PKEY_SHOW_HOLIDAYS, s_show_holidays);
}

// Parses a simple "H:MM" or "HH:MM" string into minutes-since-midnight.
// Avoids sscanf/atoi (pulls in libc bits that conflict with libpebble's link).
static int parse_hhmm_to_minutes(const char *s) {
    int h = 0, m = 0;
    const char *colon = strchr(s, ':');
    if (!colon) return -1;
    for (const char *p = s; p < colon; p++) {
        if (*p < '0' || *p > '9') return -1;
        h = h * 10 + (*p - '0');
    }
    if (colon == s) return -1;
    bool got_min = false;
    for (const char *p = colon + 1; *p; p++) {
        if (*p < '0' || *p > '9') break;
        m = m * 10 + (*p - '0');
        got_min = true;
    }
    if (!got_min || h > 23 || m > 59) return -1;
    return h * 60 + m;
}

static bool use_24h_clock(void) {
    if (s_time_format == 2) return true;
    if (s_time_format == 1) return false;
    return clock_is_24h_style();
}

static void format_clock_time(int minutes, char *out, size_t n) {
    int h = (minutes / 60) % 24;
    int m = minutes % 60;
    if (use_24h_clock()) {
        snprintf(out, n, "%02d:%02d", h, m);
    } else {
        int h12 = h % 12;
        if (h12 == 0) h12 = 12;
        snprintf(out, n, "%d:%02d", h12, m);
    }
}

static void save_weather(void) {
    persist_write_int(PKEY_TEMPERATURE, s_temperature);
    persist_write_string(PKEY_CONDITIONS, s_conditions);
    persist_write_int(PKEY_WEATHER_CODE, s_weather_code);
    persist_write_int(PKEY_CLOUD_COVER, s_cloud_cover);
    persist_write_bool(PKEY_HAVE_WEATHER, s_have_weather);
    persist_write_string(PKEY_SUNRISE, s_sunrise_str);
    persist_write_string(PKEY_SUNSET, s_sunset_str);
}

static void load_weather(void) {
    if (persist_exists(PKEY_TEMPERATURE))  s_temperature = persist_read_int(PKEY_TEMPERATURE);
    if (persist_exists(PKEY_WEATHER_CODE)) s_weather_code = persist_read_int(PKEY_WEATHER_CODE);
    if (persist_exists(PKEY_CLOUD_COVER))  s_cloud_cover = persist_read_int(PKEY_CLOUD_COVER);
    if (persist_exists(PKEY_HAVE_WEATHER)) s_have_weather = persist_read_bool(PKEY_HAVE_WEATHER);
    if (persist_exists(PKEY_CONDITIONS)) {
        persist_read_string(PKEY_CONDITIONS, s_conditions, sizeof(s_conditions));
    }
    if (persist_exists(PKEY_SUNRISE)) {
        persist_read_string(PKEY_SUNRISE, s_sunrise_str, sizeof(s_sunrise_str));
        int m = parse_hhmm_to_minutes(s_sunrise_str);
        if (m >= 0) s_sunrise_min = m;
    }
    if (persist_exists(PKEY_SUNSET)) {
        persist_read_string(PKEY_SUNSET, s_sunset_str, sizeof(s_sunset_str));
        int m = parse_hhmm_to_minutes(s_sunset_str);
        if (m >= 0) s_sunset_min = m;
    }
}

// ============================================================================
// CLASSIFICATION HELPERS
// ============================================================================


typedef enum { PHASE_NIGHT, PHASE_DAWN, PHASE_DAY, PHASE_DUSK } SkyPhase;
typedef enum { WCAT_CLEAR, WCAT_PARTLY, WCAT_CLOUDY, WCAT_RAIN, WCAT_SNOW, WCAT_STORM } WeatherCat;

static WeatherCat weather_category(int code) {
    // WMO codes 0-3 are four distinct skies, not one:
    //   0 clear sky   1 mainly clear   2 partly cloudy   3 overcast
    if (code < 0) return WCAT_CLEAR;
    if (code <= 1) return WCAT_CLEAR;
    if (code == 2) return WCAT_PARTLY;
    if (code == 3) return WCAT_CLOUDY;
    if (code <= 48) return WCAT_CLOUDY;      // fog rendered as heavy overcast
    if (code <= 67) return WCAT_RAIN;
    if (code <= 77) return WCAT_SNOW;
    if (code <= 82) return WCAT_RAIN;
    if (code <= 86) return WCAT_SNOW;
    if (code <= 99) return WCAT_STORM;
    return WCAT_CLEAR;
}

// How much sky the clouds cover, 0..100. The phone sends a real percentage;
// if it has not arrived yet, fall back to the WMO code's four coarse buckets.
static int cloud_cover_pct(int code) {
    if (s_cloud_cover >= 0) return s_cloud_cover;
    if (code < 0 || code == 0) return 0;
    if (code == 1) return 20;
    if (code == 2) return 50;
    if (code == 3) return 95;
    if (code <= 48) return 95;
    return 90;
}

static WeatherCat effective_category(WeatherCat cat, int cover) {
    if (cat == WCAT_RAIN || cat == WCAT_SNOW || cat == WCAT_STORM) return cat;
    if (cover >= 85) return WCAT_CLOUDY;
    if (cover >= 25) return WCAT_PARTLY;
    return WCAT_CLEAR;
}

static SkyPhase compute_sky_phase(int cur_min, int sunrise_min, int sunset_min) {
    int dawn_lo = sunrise_min - 30, dawn_hi = sunrise_min + 30;
    int dusk_lo = sunset_min - 30, dusk_hi = sunset_min + 30;
    if (cur_min >= dawn_lo && cur_min <= dawn_hi) return PHASE_DAWN;
    if (cur_min >= dusk_lo && cur_min <= dusk_hi) return PHASE_DUSK;
    if (cur_min > dawn_hi && cur_min < dusk_lo) return PHASE_DAY;
    return PHASE_NIGHT;
}

// ============================================================================
// SKY COLORS
// ============================================================================


// Pebble's 64-color palette only has 4 levels per channel (0, 85, 170, 255),
// truncated (not rounded) from the RGB you pass in. Every color below is
// composed from exactly those 4 levels so the result is predictable instead
// of silently collapsing to black.
static void get_sky_colors(SkyPhase phase, WeatherCat cat, GColor *top, GColor *mid, GColor *bottom) {
    if (cat != WCAT_CLEAR && cat != WCAT_PARTLY) {
        switch (phase) {
            case PHASE_NIGHT:
                *top = GColorFromRGB(0, 0, 0);
                *mid = GColorFromRGB(85, 85, 85);
                *bottom = GColorFromRGB(85, 85, 85);
                break;
            case PHASE_DAWN:
            case PHASE_DUSK:
                *top = GColorFromRGB(85, 85, 85);
                *mid = GColorFromRGB(85, 85, 85);
                *bottom = GColorFromRGB(170, 170, 170);
                break;
            case PHASE_DAY:
            default:
                *top = GColorFromRGB(85, 85, 85);
                *mid = GColorFromRGB(170, 170, 170);
                *bottom = GColorFromRGB(170, 170, 170);
                break;
        }
        if (cat == WCAT_STORM) {
            *top = GColorFromRGB(0, 0, 0);
            *mid = GColorFromRGB(0, 0, 0);
        }
        if (cat == WCAT_SNOW && phase == PHASE_DAY) {
            *bottom = GColorFromRGB(255, 255, 255);
        }
        return;
    }

    switch (phase) {
        case PHASE_NIGHT:
            *top = GColorFromRGB(0, 0, 0);
            *mid = GColorFromRGB(0, 0, 85);
            *bottom = GColorFromRGB(0, 0, 170);
            break;
        case PHASE_DAWN:
            *top = GColorFromRGB(85, 0, 85);
            *mid = GColorFromRGB(255, 85, 85);
            *bottom = GColorFromRGB(255, 170, 85);
            break;
        case PHASE_DAY:
            *top = GColorFromRGB(0, 85, 255);
            *mid = GColorFromRGB(85, 170, 255);
            *bottom = GColorFromRGB(170, 170, 255);
            break;
        case PHASE_DUSK:
        default:
            *top = GColorFromRGB(85, 0, 85);
            *mid = GColorFromRGB(255, 85, 85);
            *bottom = GColorFromRGB(255, 170, 0);
            break;
    }
}

// ============================================================================
// LAYOUT CONSTANTS
// ============================================================================


// Three hand-tuned sets, not one scaled by a ratio. The scene is pixel art:
// multiplying storefront widths and band offsets by 144/200 lands every
// careful edge on a fraction and smears it. More than that, the three
// platforms are not the same problem — the amount of open sky left over after
// the chrome differs enormously, and that is what actually drives the layout.
//
// The chrome is Pixel Mountain's "vista" arrangement throughout: status plate
// and clock ride at the top, sun times drop to the bottom edge over the street.
//
// How much sky each platform has between the clock's baseline and the tallest
// cornice:
//     emery   200x228   clock ends  70, roofs start  96  ->  26px
//     gabbro  260x260   clock ends 108, roofs start 124  ->  16px
//     basalt  144x168   clock ends  56, roofs start  72  ->  16px
// On all three the sun's disc is wider than that gap, so on all three the arc
// apexes behind the clock's colon — the one part of the digits that is mostly
// empty. See CEL_AMPLITUDE below.

#if defined(PBL_PLATFORM_GABBRO)
  // 260x260 ROUND. The corners do not exist, so the row runs off both sides
  // and the bezel takes the ends — which is fine for a street that continues
  // past the frame. What matters is that nothing which must be READ strays
  // outside the circle. The sign band at y=172..184 still spans x=8..252, so
  // signage is safe; the street below y=232 narrows fast, which is why the
  // cars sit well in from the edges.
  #define SCREEN_W        260
  #define SCREEN_H        260
  #define GROUND_Y        218
  #define STREET_Y        232
  #define ROOF_HIGHEST    124

  #define CLOCK_FONT      FONT_KEY_LECO_42_NUMBERS
  #define CLOCK_RECT_Y    58
  #define CLOCK_RECT_H    50
  #define STATUS_Y        38
  #define STATUS_PLATE_X  38
  #define STATUS_INSET    46
  #define DATE_FORMAT     "%a %b %d"
  #define SUNROW_Y        216
  #define SUNROW_FONT     FONT_KEY_GOTHIC_18_BOLD
  #define SUNROW_TEXT_W   64
  #define SUNROW_TEXT_H   20
  #define SUN_GLYPH_INSET 46
  #define SUN_TEXT_INSET  60
  #define WEATHER_RECT_W  56

  #define CEL_X_MIN       40
  #define CEL_X_MAX       220
  #define CEL_Y_BASE      146
  #define CEL_AMPLITUDE   36
  #define CEL_SUN_R       12
  #define CEL_MOON_R      11

  // Storefront bands, measured up from the sidewalk.
  #define BULK_H          4
  #define DISP_TOP        25
  #define AWN_TOP         32
  #define SIGN_TOP        46
  #define SIGN_BOT        34
  #define BELT            48
  #define UPPER_MIN       20    // least upper-storey height worth glazing
  #define WIN_H_MAX       24
  #define DOOR_W          8
  #define MULLION_STEP    9

  #define TREELINE_BASE   146
  #define TREELINE_HEIGHT 14
  #define TREELINE_AMP    8
  #define HAS_LANDMARKS   1
  #define STEEPLE_X       60
  #define STEEPLE_BASE    142
  #define TOWER_X         200
  #define TOWER_BASE      144

#elif defined(PBL_PLATFORM_EMERY)
  #define SCREEN_W        200
  #define SCREEN_H        228
  #define GROUND_Y        194   // top of the sidewalk; storefronts stand here
  #define STREET_Y        206   // kerb
  #define ROOF_HIGHEST     96   // the tallest cornice in the row (HARDWARE)

  #define CLOCK_FONT      FONT_KEY_LECO_42_NUMBERS
  #define CLOCK_RECT_Y    20
  #define CLOCK_RECT_H    50
  #define STATUS_Y        2
  #define STATUS_PLATE_X  2
  #define STATUS_INSET    6
  #define DATE_FORMAT     "%a %b %d"
  #define SUNROW_Y        204
  #define SUNROW_FONT     FONT_KEY_GOTHIC_18_BOLD
  #define SUNROW_TEXT_W   64
  #define SUNROW_TEXT_H   20
  #define SUN_GLYPH_INSET 16
  #define SUN_TEXT_INSET  30
  #define WEATHER_RECT_W  52

  #define CEL_X_MIN       8
  #define CEL_X_MAX       192
  #define CEL_Y_BASE      116
  // Apex y=72, so the sun's top edge reaches y=60 — above the clock's
  // baseline, but at the apex the body sits at x=100, behind the colon. The
  // shallower arc this replaced kept the disc buried in the ridge till midday.
  #define CEL_AMPLITUDE   44
  #define CEL_SUN_R       12
  #define CEL_MOON_R      11

  #define BULK_H          4
  #define DISP_TOP        25
  #define AWN_TOP         32
  #define SIGN_TOP        46
  #define SIGN_BOT        34
  #define BELT            48
  #define UPPER_MIN       20
  #define WIN_H_MAX       24
  #define DOOR_W          8
  #define MULLION_STEP    9

  #define TREELINE_BASE   116
  #define TREELINE_HEIGHT 12
  #define TREELINE_AMP    8
  #define HAS_LANDMARKS   1
  #define STEEPLE_X       46
  #define STEEPLE_BASE    112
  #define TOWER_X         168
  #define TOWER_BASE      114

#else
  // basalt / flint — 144x168, and by far the tightest of the three.
  //
  // Two things had to give here. The sign band cannot shrink below 13px,
  // because the 3x5 font plus padding needs exactly that and the lettering is
  // the whole point of the row — so every other band was cut instead. And at
  // 144px across, five storefronts leaves 29px each, which cannot hold
  // "HARDWARE" (31px of glyphs). Basalt therefore gets FOUR wider shops with
  // shorter names, not five cramped ones.
  //
  // There is also no room for the steeple and water tower: at this scale they
  // would have to sit inside the clock. Basalt gets the wooded ridge only.
  #define SCREEN_W        144
  #define SCREEN_H        168
  #define GROUND_Y        142
  #define STREET_Y        152
  #define ROOF_HIGHEST     72

  #define CLOCK_FONT      FONT_KEY_LECO_32_BOLD_NUMBERS
  #define CLOCK_RECT_Y    18
  #define CLOCK_RECT_H    38
  #define STATUS_Y        2
  #define STATUS_PLATE_X  2
  #define STATUS_INSET    4
  #define DATE_FORMAT     "%a %d"     // no room for the month at 144px
  #define SUNROW_Y        148
  #define SUNROW_FONT     FONT_KEY_GOTHIC_14_BOLD
  #define SUNROW_TEXT_W   48
  #define SUNROW_TEXT_H   18
  #define SUN_GLYPH_INSET 12
  #define SUN_TEXT_INSET  22
  #define WEATHER_RECT_W  44

  #define CEL_X_MIN       6
  #define CEL_X_MAX       138
  #define CEL_Y_BASE      84
  #define CEL_AMPLITUDE   30
  #define CEL_SUN_R       9
  #define CEL_MOON_R      8

  #define BULK_H          3
  #define DISP_TOP        19
  #define AWN_TOP         25
  #define SIGN_TOP        39
  #define SIGN_BOT        27    // still 13px of board — the font sets this floor
  #define BELT            41
  #define UPPER_MIN       14    // lower than the others, or nothing gets glazed
  #define WIN_H_MAX       18
  #define DOOR_W          7
  #define MULLION_STEP    8

  #define TREELINE_BASE   84
  #define TREELINE_HEIGHT 10
  #define TREELINE_AMP    6
  #define HAS_LANDMARKS   0
  #define STEEPLE_X       0
  #define STEEPLE_BASE    0
  #define TOWER_X         0
  #define TOWER_BASE      0
#endif

// The sky's three bands are sized against the highest roofline, not the
// sidewalk, so the band boundaries land where the mock-ups put them. The
// bottom band then runs all the way down to the sidewalk, because rooflines
// vary and anything a lower building doesn't cover has to be sky, not the
// black the window starts as.
#define SKY_BAND_REF    ROOF_HIGHEST
#define SKY_FILL_Y      GROUND_Y
#define SKY_BOTTOM_Y    SKY_FILL_Y     // precip code calls it this

// ============================================================================
// PIXEL / COLOUR PRIMITIVES
// ============================================================================


// Colours are carried as raw RGB triples rather than GColor so that darken()
// and lighten() can step whole palette levels, the way the mock-ups do. They
// convert to GColor only at the moment of drawing.
typedef struct { uint8_t r, g, b; } RGB;

static GColor rgbc(RGB c) { return GColorFromRGB(c.r, c.g, c.b); }

static uint8_t sub85(uint8_t v) { return v >= 85 ? v - 85 : 0; }
static uint8_t add85(uint8_t v) { return v >= 170 ? 255 : v + 85; }

static RGB darken(RGB c)  { return (RGB){ sub85(c.r), sub85(c.g), sub85(c.b) }; }
static RGB lighten(RGB c) { return (RGB){ add85(c.r), add85(c.g), add85(c.b) }; }

static bool is_light(RGB c) { return (int)c.r + (int)c.g + (int)c.b >= 384; }

static const RGB BLACK = {0, 0, 0};
static const RGB LIT_WIN = {255, 255, 85};
static const RGB SNOW = {255, 255, 255};

static void px(GContext *ctx, int x, int y, RGB c) {
    if (x < 0 || x >= SCREEN_W || y < 0 || y >= SCREEN_H) return;
    graphics_context_set_fill_color(ctx, rgbc(c));
    graphics_fill_rect(ctx, GRect(x, y, 1, 1), 0, GCornerNone);
}

static void vline(GContext *ctx, int x, int y0, int y1, RGB c) {
    if (x < 0 || x >= SCREEN_W) return;
    if (y0 > y1) { int t = y0; y0 = y1; y1 = t; }
    if (y1 < 0 || y0 > SCREEN_H - 1) return;
    if (y0 < 0) y0 = 0;
    if (y1 > SCREEN_H - 1) y1 = SCREEN_H - 1;
    graphics_context_set_fill_color(ctx, rgbc(c));
    graphics_fill_rect(ctx, GRect(x, y0, 1, y1 - y0 + 1), 0, GCornerNone);
}

static void hline(GContext *ctx, int x0, int x1, int y, RGB c) {
    if (y < 0 || y > SCREEN_H - 1) return;
    if (x0 > x1) { int t = x0; x0 = x1; x1 = t; }
    if (x1 < 0 || x0 >= SCREEN_W) return;
    if (x0 < 0) x0 = 0;
    if (x1 >= SCREEN_W) x1 = SCREEN_W - 1;
    graphics_context_set_fill_color(ctx, rgbc(c));
    graphics_fill_rect(ctx, GRect(x0, y, x1 - x0 + 1, 1), 0, GCornerNone);
}

static void fill_rect(GContext *ctx, int x0, int y0, int x1, int y1, RGB c) {
    if (x0 > x1) { int t = x0; x0 = x1; x1 = t; }
    if (y0 > y1) { int t = y0; y0 = y1; y1 = t; }
    if (x0 < 0) x0 = 0;
    if (y0 < 0) y0 = 0;
    if (x1 >= SCREEN_W) x1 = SCREEN_W - 1;
    if (y1 > SCREEN_H - 1) y1 = SCREEN_H - 1;
    if (x1 < x0 || y1 < y0) return;
    graphics_context_set_fill_color(ctx, rgbc(c));
    graphics_fill_rect(ctx, GRect(x0, y0, x1 - x0 + 1, y1 - y0 + 1), 0, GCornerNone);
}

static void frame_rect(GContext *ctx, int x0, int y0, int x1, int y1, RGB c) {
    hline(ctx, x0, x1, y0, c);
    hline(ctx, x0, x1, y1, c);
    vline(ctx, x0, y0, y1, c);
    vline(ctx, x1, y0, y1, c);
}

static void disc(GContext *ctx, int cx, int cy, int r, RGB c) {
    graphics_context_set_fill_color(ctx, rgbc(c));
    graphics_fill_circle(ctx, GPoint(cx, cy), r);
}

// 2x2 ordered Bayer. Keying the mask off x alone turns "50%" into solid
// vertical stripes; the matrix gives a real checkerboard.
static bool dither(int x, int y, int level) {
    static const uint8_t m[2][2] = {{0, 2}, {3, 1}};
    return m[y & 1][x & 1] < level;
}

// Cheap deterministic hash in place of noise(). Same input always gives the
// same speckle, so the wall grain does not crawl from one minute to the next.
// Every term is widened to uint32_t *before* multiplying. Done in int the
// products overflow, which is undefined behaviour — and GCC does not merely
// warn, it assumes the loop calling this can never reach the overflowing
// iteration and miscompiles the caller.
static int hash3(int x, int y, int seed) {
    uint32_t h = (uint32_t)x * 374761393u
               + (uint32_t)y * 668265263u
               + (uint32_t)seed * 69069u;
    h = (h ^ (h >> 13)) * 1274126177u;
    return (int)((h ^ (h >> 16)) & 0xFF);      // 0..255
}

// ============================================================================
// MINI FONT (3x5, variable width)
// ============================================================================


// Shop signage is the single biggest difference between "coloured slabs" and
// "a town". M, N and W get extra columns — at three pixels wide their
// diagonals collapse and every one renders as the same blob.
//
// Bit i of each row is column i, leftmost first.
typedef struct { uint8_t w; uint8_t row[5]; } Glyph;

static const Glyph FONT_AZ[26] = {
    {3, {2, 5, 7, 5, 5}},        // A
    {3, {3, 5, 3, 5, 3}},        // B
    {3, {6, 1, 1, 1, 6}},        // C
    {3, {3, 5, 5, 5, 3}},        // D
    {3, {7, 1, 3, 1, 7}},        // E
    {3, {7, 1, 3, 1, 1}},        // F
    {3, {6, 1, 5, 5, 6}},        // G
    {3, {5, 5, 7, 5, 5}},        // H
    {3, {7, 2, 2, 2, 7}},        // I
    {3, {6, 4, 4, 5, 2}},        // J
    {3, {5, 5, 3, 5, 5}},        // K
    {3, {1, 1, 1, 1, 7}},        // L
    {5, {17, 27, 21, 17, 17}},   // M
    {4, {9, 11, 13, 9, 9}},      // N
    {3, {7, 5, 5, 5, 7}},        // O
    {3, {3, 5, 3, 1, 1}},        // P
    {3, {7, 5, 5, 7, 4}},        // Q
    {3, {3, 5, 3, 5, 5}},        // R
    {3, {6, 1, 2, 4, 3}},        // S
    {3, {7, 2, 2, 2, 2}},        // T
    {3, {5, 5, 5, 5, 7}},        // U
    {3, {5, 5, 5, 5, 2}},        // V
    {5, {17, 17, 21, 27, 17}},   // W
    {3, {5, 5, 2, 5, 5}},        // X
    {3, {5, 5, 2, 2, 2}},        // Y
    {3, {7, 4, 2, 1, 7}},        // Z
};

static const Glyph FONT_09[10] = {
    {3, {7, 5, 5, 5, 7}},        // 0
    {3, {2, 3, 2, 2, 7}},        // 1
    {3, {3, 4, 2, 1, 7}},        // 2
    {3, {7, 4, 6, 4, 7}},        // 3
    {3, {5, 5, 7, 4, 4}},        // 4
    {3, {7, 1, 3, 4, 3}},        // 5
    {3, {6, 1, 7, 5, 7}},        // 6
    {3, {7, 4, 2, 2, 2}},        // 7
    {3, {7, 5, 7, 5, 7}},        // 8
    {3, {7, 5, 7, 4, 3}},        // 9
};

static const Glyph FONT_SPACE = {1, {0, 0, 0, 0, 0}};

static const Glyph *glyph_for(char c) {
    if (c >= 'a' && c <= 'z') c = c - 'a' + 'A';
    if (c >= 'A' && c <= 'Z') return &FONT_AZ[c - 'A'];
    if (c >= '0' && c <= '9') return &FONT_09[c - '0'];
    return &FONT_SPACE;
}

#define FONT_GAP 1

static int text_width(const char *s) {
    int w = 0;
    for (const char *p = s; *p; p++) w += glyph_for(*p)->w + FONT_GAP;
    return w > 0 ? w - FONT_GAP : 0;
}

static void draw_text(GContext *ctx, const char *s, int x, int y, RGB c) {
    for (const char *p = s; *p; p++) {
        const Glyph *g = glyph_for(*p);
        for (int j = 0; j < 5; j++) {
            for (int i = 0; i < g->w; i++) {
                if (g->row[j] & (1 << i)) px(ctx, x + i, y + j, c);
            }
        }
        x += g->w + FONT_GAP;
    }
}

// Light text on a mid-tone sign board needs the shadow or it dissolves.
static void draw_text_centered(GContext *ctx, const char *s, int cx, int y,
                               RGB c, RGB shadow) {
    int x = cx - text_width(s) / 2;
    draw_text(ctx, s, x + 1, y + 1, shadow);
    draw_text(ctx, s, x, y, c);
}

// Half-coverage dither, for the faded advertisement painted on the brick.
static void draw_text_ghost(GContext *ctx, const char *s, int cx, int y, RGB c) {
    int x = cx - text_width(s) / 2;
    for (const char *p = s; *p; p++) {
        const Glyph *g = glyph_for(*p);
        for (int j = 0; j < 5; j++) {
            for (int i = 0; i < g->w; i++) {
                if ((g->row[j] & (1 << i)) && dither(x + i, y + j, 2)) {
                    px(ctx, x + i, y + j, c);
                }
            }
        }
        x += g->w + FONT_GAP;
    }
}

// ============================================================================
// SEASONS
// ============================================================================


// On a street the season shows in two places: the trees, and whether there is
// snow lying on the cornices and the sidewalk. That is enough — there is no
// holiday dressing here, the same as Pixel Mountain.

typedef enum { SEA_WINTER, SEA_SPRING, SEA_SUMMER, SEA_AUTUMN } Season;

static Season s_season = SEA_SUMMER;

static void update_season(void) {
    time_t now = time(NULL);
    struct tm *t = localtime(&now);
    if (!t) return;
    int m = t->tm_mon;                      // 0 = January
    if (m == 11 || m <= 1)      s_season = SEA_WINTER;
    else if (m <= 4)            s_season = SEA_SPRING;
    else if (m <= 7)            s_season = SEA_SUMMER;
    else                        s_season = SEA_AUTUMN;
}

static bool trees_are_bare(void) { return s_season == SEA_WINTER; }
static bool snow_on_ground(void) { return s_season == SEA_WINTER; }

// ============================================================================
// HOLIDAYS
// ============================================================================


// Main Street decorates, which is the whole reason this face wanted holidays
// where Pixel Mountain did not: bunting, pennants, wreaths and lights all hang
// on a storefront row and have nowhere to go on a mountainside.
//
// Three of these fall on a computed weekday rather than a fixed date, so they
// are derived from today's own weekday rather than a calendar table:
//
//     Memorial Day    last Monday in May
//     Labor Day       first Monday in September
//     Thanksgiving    fourth Thursday in November
//
// Windows, chosen so a holiday is worth the code that draws it. A single day
// of dressing is a lot of work for 24 hours nobody may be looking:
//
//     Valentine's     Feb 14 +/- 3      a week
//     Memorial Day    Sat..Mon          the long weekend
//     Fourth of July  Jul 4 +/- 3       a week
//     Labor Day       Sat..Mon          the long weekend
//     Pride           all June
//     Halloween       all October
//     Thanksgiving    Thu +/- 3
//     Christmas       all December
//     New Year        Dec 31 after dark, through to first light on Jan 1
//
// New Year sits ON TOP of December's Christmas dressing rather than replacing
// it, the same way Pixel City does it — the lights do not come down for one
// night. It only wins after dark, so Dec 31 by day is still Christmas.

typedef enum {
    HOL_NONE, HOL_VALENTINES, HOL_MEMORIAL, HOL_JULY4, HOL_LABOR,
    HOL_HALLOWEEN, HOL_THANKSGIVING, HOL_CHRISTMAS, HOL_NEW_YEAR,
    HOL_PRIDE           // appended, so the earlier values (and the tools'
                        // name tables) keep their numbers
} Holiday;

static Holiday s_holiday = HOL_NONE;
static bool s_fireworks = false;      // Jul 4 / New Year, after dark only

// Day-of-month of the first `want` weekday (0 = Sunday) in the month
// containing (mday, wday). Derived from today's own weekday, so there is no
// calendar table and no dependence on the year.
static int first_weekday_of_month(int mday, int wday, int want) {
    int wd_of_1 = (((wday - (mday - 1)) % 7) + 7) % 7;
    return 1 + (((want - wd_of_1) % 7) + 7) % 7;
}

static int last_weekday_of_month(int mday, int wday, int want, int days_in_month) {
    int d = first_weekday_of_month(mday, wday, want);
    while (d + 7 <= days_in_month) d += 7;
    return d;
}

static void update_holiday(int cur_min, int sunrise_min, int sunset_min) {
    s_holiday = HOL_NONE;
    s_fireworks = false;
    if (!s_show_holidays) return;

    time_t now = time(NULL);
    struct tm *t = localtime(&now);
    if (!t) return;
    int mon = t->tm_mon + 1;          // 1 = January
    int day = t->tm_mday;
    int wday = t->tm_wday;            // 0 = Sunday

    bool after_dark = (cur_min > sunset_min) || (cur_min < sunrise_min);

    switch (mon) {
        case 1:
            // The small hours of New Year's Day still belong to the party.
            if (day == 1 && cur_min < sunrise_min) {
                s_holiday = HOL_NEW_YEAR;
                s_fireworks = true;
            }
            break;
        case 2:
            if (day >= 11 && day <= 17) s_holiday = HOL_VALENTINES;
            break;
        case 5: {
            int monday = last_weekday_of_month(day, wday, 1, 31);
            if (day >= monday - 2 && day <= monday) s_holiday = HOL_MEMORIAL;
            break;
        }
        case 6:
            s_holiday = HOL_PRIDE;
            break;
        case 7:
            if (day >= 1 && day <= 7) {
                s_holiday = HOL_JULY4;
                if (after_dark) s_fireworks = true;
            }
            break;
        case 8: {
            // Labor Day's long weekend can open in AUGUST. The first Monday in
            // September falls anywhere from the 1st to the 7th, and when it is
            // the 1st or 2nd the Saturday and Sunday are Aug 30/31 — outside
            // the September branch entirely. Without this the whole weekend
            // collapsed to a single day in 2025, 2031 and 2036, and to two in
            // 2030. Memorial Day needs no equivalent: the last Monday in May
            // is never earlier than the 25th, so its weekend cannot leave May.
            if (day >= 30) {
                int wd_sep1 = (wday + (32 - day)) % 7;
                int monday = 1 + ((((1 - wd_sep1) % 7) + 7) % 7);
                if ((31 - day) + monday <= 2) s_holiday = HOL_LABOR;
            }
            break;
        }
        case 9: {
            int monday = first_weekday_of_month(day, wday, 1);
            if (day >= monday - 2 && day <= monday) s_holiday = HOL_LABOR;
            break;
        }
        case 10:
            s_holiday = HOL_HALLOWEEN;
            break;
        case 11: {
            int thu = first_weekday_of_month(day, wday, 4) + 21;
            if (day >= thu - 3 && day <= thu + 3) s_holiday = HOL_THANKSGIVING;
            break;
        }
        case 12:
            s_holiday = HOL_CHRISTMAS;
            // New Year's Eve after dark takes over, keeping the lights up.
            if (day == 31 && after_dark) {
                s_holiday = HOL_NEW_YEAR;
                s_fireworks = true;
            }
            break;
        default:
            break;
    }
}


// ============================================================================
// SCENE PALETTES
// ============================================================================


// Tone index into every palette below. Dawn and dusk share one set — they are
// the same light — and a genuinely overcast day gets its own muted column
// rather than being drawn in full noon colour under a grey sky.
typedef enum { TONE_DAY = 0, TONE_DULL, TONE_DUSK, TONE_NIGHT } Tone;

static Tone tone_for(SkyPhase phase, WeatherCat cat) {
    if (phase == PHASE_NIGHT) return TONE_NIGHT;
    if (phase == PHASE_DAWN || phase == PHASE_DUSK) return TONE_DUSK;
    // Snow belongs in this list with rain and overcast. It was missing, so a
    // snowy afternoon drew a grey sky (get_sky_colors puts every non-clear
    // category down the grey ramp) over a town still in full noon colour.
    if (cat == WCAT_CLOUDY || cat == WCAT_RAIN || cat == WCAT_SNOW
        || cat == WCAT_STORM) return TONE_DULL;
    return TONE_DAY;
}

typedef enum {
    F_CREAM, F_BRICK_RED, F_SAGE, F_TAN, F_CLAPBOARD, F_BRICK_DARK, F_COUNT
} FacadeId;

static const RGB FACADE[F_COUNT][4] = {
    /* cream      */ {{255,255,170}, {170,170,170}, {255,170, 85}, { 85, 85, 85}},
    /* brick_red  */ {{170, 85,  0}, {170, 85,  0}, {170, 85,  0}, { 85,  0,  0}},
    /* sage       */ {{ 85,170, 85}, { 85, 85, 85}, { 85, 85,  0}, {  0, 85,  0}},
    /* tan        */ {{255,170, 85}, {170,170, 85}, {170, 85,  0}, { 85, 85,  0}},
    /* clapboard  */ {{ 85,170,170}, { 85, 85, 85}, { 85, 85,170}, {  0,  0, 85}},
    /* brick_dark */ {{ 85,  0,  0}, { 85,  0,  0}, { 85,  0,  0}, { 85,  0,  0}},
};

static const RGB ROOF_C[4]     = {{ 85, 85, 85}, { 85, 85, 85}, { 85,  0, 85}, {  0,  0,  0}};
static const RGB RIM_C[4]      = {{ 85,  0,  0}, { 85,  0,  0}, {  0,  0,  0}, {  0,  0,  0}};
static const RGB SIDEWALK_C[4] = {{170,170,170}, {170,170,170}, {170,170,170}, { 85, 85, 85}};
static const RGB CURB_C[4]     = {{ 85, 85, 85}, { 85, 85, 85}, { 85,  0, 85}, {  0,  0,  0}};
static const RGB STREET_C[4]   = {{ 85, 85, 85}, { 85, 85, 85}, { 85,  0, 85}, {  0,  0,  0}};
static const RGB LANE_C[4]     = {{255,255, 85}, {255,255, 85}, {255,255,170}, {170,170, 85}};
static const RGB DARK_WIN[4]   = {{ 85,170,255}, { 85, 85,170}, { 85,  0, 85}, {  0,  0, 85}};
static const RGB RIDGE_C[4]    = {{  0, 85,  0}, {  0, 85, 85}, {  0, 85, 85}, {  0,  0, 85}};
static const RGB LANDMARK_C[4] = {{170,170,170}, {170,170,170}, {255,170, 85}, { 85, 85,170}};

// Tree foliage: dark body then a lit speckle over it. Winter never reaches
// here — bare branches are drawn as a silhouette instead.
static const RGB TREE_DARK[4][4] = {
    /*        day            dull           dusk           night      */
    /*winter*/{{ 85, 85,  0}, { 85, 85,  0}, {  0,  0,  0}, {  0,  0,  0}},
    /*spring*/{{  0,170, 85}, {  0, 85, 85}, {  0, 85, 85}, {  0, 85,  0}},
    /*summer*/{{  0, 85,  0}, {  0, 85,  0}, {  0, 85,  0}, {  0,  0,  0}},
    /*autumn*/{{170, 85,  0}, {170, 85,  0}, { 85, 85,  0}, { 85,  0,  0}},
};
static const RGB TREE_LIT[4][4] = {
    /*winter*/{{170,170, 85}, {170,170, 85}, { 85, 85, 85}, { 85, 85, 85}},
    /*spring*/{{170,255, 85}, { 85,170, 85}, { 85,170, 85}, {  0,170, 85}},
    /*summer*/{{  0,170,  0}, {  0,170,  0}, { 85, 85,  0}, {  0, 85,  0}},
    /*autumn*/{{255,170,  0}, {255,170, 85}, {255, 85,  0}, {170, 85,  0}},
};

// ============================================================================
// DRAWING: SKY
// ============================================================================


static void draw_sky(GContext *ctx, GRect bounds, GColor top, GColor mid, GColor bottom) {
    int band_h = SKY_BAND_REF / 3;
    graphics_context_set_fill_color(ctx, top);
    graphics_fill_rect(ctx, GRect(0, 0, bounds.size.w, band_h), 0, GCornerNone);
    graphics_context_set_fill_color(ctx, mid);
    graphics_fill_rect(ctx, GRect(0, band_h, bounds.size.w, band_h), 0, GCornerNone);
    graphics_context_set_fill_color(ctx, bottom);
    graphics_fill_rect(ctx, GRect(0, band_h * 2, bounds.size.w, SKY_FILL_Y - band_h * 2),
                       0, GCornerNone);
}

// ============================================================================
// DRAWING: STARS
// ============================================================================


// Kept above the rooflines. Stars placed lower would simply be painted over by
// the buildings, which is correct but wasted. On gabbro they are also kept
// inside the circle — the round face has no corners to put them in.
#if defined(PBL_PLATFORM_GABBRO)
static const int16_t s_star_x[] = {70, 200, 46, 226, 90, 176, 60, 210, 130, 40, 240, 108, 152};
static const int16_t s_star_y[] = {66, 66, 96, 96, 52, 52, 110, 110, 46, 116, 116, 118, 114};
#elif defined(PBL_PLATFORM_EMERY)
static const int16_t s_star_x[] = {6, 10, 20, 186, 192, 180, 60, 100, 140, 40, 150, 116, 74};
static const int16_t s_star_y[] = {26, 64, 32, 36, 52, 64, 73, 75, 72, 86, 88, 90, 84};
#else
static const int16_t s_star_x[] = {4, 8, 30, 132, 138, 126, 48, 96, 118, 34, 68, 140, 88};
static const int16_t s_star_y[] = {18, 46, 20, 22, 38, 46, 58, 60, 30, 64, 66, 62, 54};
#endif
#define STAR_COUNT (int)(sizeof(s_star_x) / sizeof(s_star_x[0]))

static void draw_stars(GContext *ctx, int frame) {
    graphics_context_set_fill_color(ctx, GColorWhite);
    for (int i = 0; i < STAR_COUNT; i++) {
        if (((i + frame) % 3) == 0) continue;      // deterministic twinkle
        graphics_fill_rect(ctx, GRect(s_star_x[i], s_star_y[i], 1, 1), 0, GCornerNone);
    }
}

// ============================================================================
// DRAWING: SUN / MOON
// ============================================================================


static void draw_sun(GContext *ctx, GPoint c, int r) {
    graphics_context_set_fill_color(ctx, GColorFromRGB(255, 170, 0));
    graphics_fill_circle(ctx, c, r - 2);
    graphics_context_set_fill_color(ctx, GColorFromRGB(255, 255, 0));
    graphics_fill_circle(ctx, c, r - 4);

    // Dithered corona, keyed to the offset from the sun's own centre rather
    // than to absolute screen position — keyed absolutely it crawls as the sun
    // steps across the sky, which reads as flicker rather than as glow.
    graphics_context_set_fill_color(ctx, GColorFromRGB(255, 170, 85));
    int inner = (r - 2) * (r - 2), outer = r * r;
    for (int dy = -r; dy <= r; dy++) {
        for (int dx = -r; dx <= r; dx++) {
            int d2 = dx * dx + dy * dy;
            if (d2 > outer || d2 <= inner) continue;
            if (((dx + dy) & 1) != 0) continue;
            graphics_fill_rect(ctx, GRect(c.x + dx, c.y + dy, 1, 1), 0, GCornerNone);
        }
    }
}

// Age of the moon within the ~29.53 day synodic month, as 0..999.
// Drives BOTH the drawn phase and the moon's position in the sky — they are
// the same physical quantity, so they must come from one source.
static int moon_age_frac1000(void) {
    int64_t now = (int64_t)time(NULL);
    const int64_t ref_new_moon = 947182440;  // 2000-01-06 18:14 UTC
    const int64_t synodic_sec = 2551443;     // ~29.53059 days
    int64_t age_sec = (now - ref_new_moon) % synodic_sec;
    if (age_sec < 0) age_sec += synodic_sec;
    return (int)((age_sec * 1000) / synodic_sec);
}

typedef struct { int8_t x, y, r; } Mare;
static const Mare s_maria[] = {
    {-36, -36, 30},   // Mare Imbrium
    {  6, -34, 20},   // Mare Serenitatis
    { 30, -14, 21},   // Mare Tranquillitatis
    {-62,   2, 24},   // Oceanus Procellarum
    {-28,  40, 19},   // Mare Nubium
};

static int disc_hw(int r, int dy) {
    int hw = 0;
    while ((hw + 1) * (hw + 1) + dy * dy <= r * r) hw++;
    return hw;
}

static int moon_terminator(int32_t k, int hw) {
    return (int)(((int64_t)k * hw) / TRIG_MAX_RATIO);
}

static void draw_moon(GContext *ctx, GPoint c, int r, int age1000) {
    int32_t angle = (int32_t)(((int64_t)age1000 * TRIG_MAX_ANGLE) / 1000);
    int32_t k = cos_lookup(angle);          // +max at new, -max at full
    bool waxing = age1000 < 500;

    GColor lit  = GColorFromRGB(255, 255, 170);
    GColor dark = GColorFromRGB(85, 85, 85);      // earthshine, not sky

    for (int dy = -r; dy <= r; dy++) {
        int hw = disc_hw(r, dy);
        int lim = moon_terminator(k, hw);
        if (lim < -hw) lim = -hw;
        if (lim > hw + 1) lim = hw + 1;
        int y = c.y + dy;
        if (waxing) {
            if (lim > -hw) {
                graphics_context_set_fill_color(ctx, dark);
                graphics_fill_rect(ctx, GRect(c.x - hw, y, lim + hw, 1), 0, GCornerNone);
            }
            if (lim <= hw) {
                graphics_context_set_fill_color(ctx, lit);
                graphics_fill_rect(ctx, GRect(c.x + lim, y, hw - lim + 1, 1), 0, GCornerNone);
            }
        } else {
            if (lim <= hw) {
                graphics_context_set_fill_color(ctx, lit);
                graphics_fill_rect(ctx, GRect(c.x - hw, y, hw - lim + 1, 1), 0, GCornerNone);
            }
            if (-lim < hw) {
                graphics_context_set_fill_color(ctx, dark);
                graphics_fill_rect(ctx, GRect(c.x - lim + 1, y, hw + lim, 1), 0, GCornerNone);
            }
        }
    }

    GColor sea_lit  = GColorFromRGB(170, 170, 85);
    GColor sea_dark = GColorFromRGB(85, 85, 0);
    for (unsigned m = 0; m < sizeof(s_maria) / sizeof(s_maria[0]); m++) {
        int mx = (s_maria[m].x * r) / 100;
        int my = (s_maria[m].y * r) / 100;
        int rx = (s_maria[m].r * r * 115) / 10000; if (rx < 1) rx = 1;
        int ry = (s_maria[m].r * r *  90) / 10000; if (ry < 1) ry = 1;
        for (int ey = -ry; ey <= ry; ey++) {
            for (int ex = -rx; ex <= rx; ex++) {
                if (ex * ex * ry * ry + ey * ey * rx * rx > rx * rx * ry * ry) continue;
                int dx = mx + ex, dy = my + ey;
                if (dx * dx + dy * dy > r * r) continue;
                int hw = disc_hw(r, dy);
                int lim = moon_terminator(k, hw);
                bool is_lit = waxing ? (dx >= lim) : (dx <= -lim);
                graphics_context_set_fill_color(ctx, is_lit ? sea_lit : sea_dark);
                graphics_fill_rect(ctx, GRect(c.x + dx, c.y + dy, 1, 1), 0, GCornerNone);
            }
        }
    }
}

static bool minute_in_window(int t, int start, int end) {
    if (start <= end) return t >= start && t <= end;
    return t >= start || t <= end;
}

static int arc_frac1000(int cur_min, int rise, int set) {
    int span = (set - rise + 1440) % 1440;
    if (span == 0) span = 1;
    int elapsed = (cur_min - rise + 1440) % 1440;
    if (elapsed > span) elapsed = span;
    return (elapsed * 1000) / span;
}

static void draw_celestial_body(GContext *ctx, bool is_sun, int frac1000, int age1000) {
    int x = CEL_X_MIN + (frac1000 * (CEL_X_MAX - CEL_X_MIN)) / 1000;
    int32_t angle = (int32_t)(((int64_t)frac1000 * (TRIG_MAX_ANGLE / 2)) / 1000);
    int32_t s = sin_lookup(angle);
    int y = CEL_Y_BASE - (int)(((int64_t)s * CEL_AMPLITUDE) / TRIG_MAX_RATIO);

    if (is_sun) draw_sun(ctx, GPoint(x, y), CEL_SUN_R);
    else        draw_moon(ctx, GPoint(x, y), CEL_MOON_R, age1000);
}

// ============================================================================
// DRAWING: BACKGROUND (ridge, steeple, water tower)
// ============================================================================


// A wooded ridge behind the town, so the roofline does not butt straight into
// empty sky.
//
// Two constraints fix where this can live. It has to reach ABOVE the lowest
// cornice (CAFE, y=114) or the buildings bury it completely — the first pass
// put its crest at y=106 and precisely one pixel of it survived. And it has to
// extend BELOW that same cornice, or a band of bare sky shows under the trees
// and the whole ridge appears to float. So it is drawn tall: crests between
// y=91 and y=112, filling down to y=116, which is under every roof in the row.
// Each building then reveals a different amount of it, which is what keeps it
// from reading as a green stripe ruled across the frame.
static void draw_treeline(GContext *ctx, Tone tone) {
    RGB c = RIDGE_C[tone];
    RGB tip = darken(c);
    for (int x = 0; x < SCREEN_W; x++) {
        int wob = (hash3(x / 3, 1, 2) * 5) / 255;
        // A slow sine, taken from the trig lookup so no floats are involved.
        int32_t s = sin_lookup(DEG_TO_TRIGANGLE((x * 3) % 360));
        int t = TREELINE_BASE - TREELINE_HEIGHT
                - (int)(((int64_t)s * TREELINE_AMP) / TRIG_MAX_RATIO) - wob;
        vline(ctx, x, t, TREELINE_BASE, c);
        if (hash3(x, 3, 5) > 190) px(ctx, x, t, tip);
        // In winter the street trees go bare and the sidewalk turns white; a
        // ridge still in full summer green behind that reads as a mistake.
        if (snow_on_ground()) {
            for (int k = 0; k < 3; k++) {
                if (dither(x, t + k, 2)) px(ctx, x, t + k, SNOW);
            }
        }
    }
}

static void draw_steeple(GContext *ctx, int x, int base_y, Tone tone) {
    RGB body = LANDMARK_C[tone];
    fill_rect(ctx, x, base_y - 16, x + 7, base_y, body);
    for (int k = 0; k < 11; k++) {
        int hw = 3 - k / 4;
        if (hw < 0) hw = 0;
        hline(ctx, x + 3 - hw, x + 3 + hw, base_y - 17 - k, body);
    }
    vline(ctx, x + 3, base_y - 32, base_y - 29, body);      // cross
    hline(ctx, x + 2, x + 4, base_y - 31, body);
}

static void draw_water_tower(GContext *ctx, int x, int base_y, Tone tone) {
    RGB body = LANDMARK_C[tone];
    RGB leg = (tone == TONE_DAY || tone == TONE_DULL) ? (RGB){85, 85, 85} : BLACK;
    fill_rect(ctx, x - 8, base_y - 22, x + 8, base_y - 14, body);
    hline(ctx, x - 8, x + 8, base_y - 22, leg);
    for (int k = 0; k < 4; k++) {
        hline(ctx, x - 8 + k, x + 8 - k, base_y - 14 + k, body);
    }
    hline(ctx, x - 1, x, base_y - 25, body);
    for (int i = 0; i < 4; i++) {
        static const int dxs[4] = {-6, -2, 2, 6};
        vline(ctx, x + dxs[i], base_y - 11, base_y, leg);
    }
    hline(ctx, x - 7, x + 7, base_y - 6, leg);
}

// ============================================================================
// DRAWING: STOREFRONTS
// ============================================================================
//
// Vertical bands, measured UP from the sidewalk so they stay put no matter how
// tall the building is. Deriving them from the roofline instead — which the
// first mock-up pass did — makes the sign band grow with the building until it
// swallows the upper-storey windows.
//
// The band offsets themselves are per-platform, up in LAYOUT CONSTANTS; on
// emery they read:
//
//   ground-4  .. ground     bulkhead (kick plate)
//   ground-25 .. ground-5   display window + door
//   ground-32 .. ground-26  awning (optional, overhangs 2px each side)
//   ground-46 .. ground-34  sign board  (13px: 5px letters + padding)
//   ground-48 .. ground-47  belt course
//   roof+cap  .. ground-49  upper storey (windows if >= UPPER_MIN of room)

typedef enum { CORN_FLAT, CORN_DENTIL, CORN_STEPPED, CORN_PEAK } Cornice;

typedef struct {
    // uint16_t, not uint8_t: gabbro is 260px wide and its last storefront ends
    // at x=259, which silently wrapped to 3 in a byte.
    uint16_t x0, x1;
    uint8_t roof;
    uint8_t facade;          // FacadeId
    const char *name;
    RGB sign_bg, sign_fg;
    bool has_awning;
    RGB awn_a, awn_b;
    uint8_t lit_mask;        // bit per upper-storey window
    uint8_t cornice;         // Cornice
    const char *ghost;       // faded painted advertisement, or NULL
} Shop;

// Widths and rooflines are all different on purpose. A row of storefronts at
// one height is a wall; the same row with roofs stepping is a town, and the
// varied widths do the same job horizontally.
//
// A shop's usable sign width is (x1 - x0 - 8). Check any name you add against
// text_width(): "HARDWARE" is 31px of glyphs and so needs a 39px shop, which
// is why basalt drops to four shops and shorter names.

#if defined(PBL_PLATFORM_GABBRO)
// Six shops across 260. Roofs step 124/132/128/140/136/142.
static const Shop SHOPS[] = {
    {  0,  44, 124, F_CREAM,      "BAKERY",   {85, 0, 0},      {255, 255, 170},
       true,  {255, 85, 85}, {255, 255, 255}, 0x1, CORN_DENTIL,  NULL   },
    { 44,  88, 132, F_BRICK_RED,  "HARDWARE", {0, 0, 85},      {255, 255, 255},
       false, {0, 0, 0},     {0, 0, 0},       0x2, CORN_STEPPED, "FEED" },
    { 88, 132, 128, F_SAGE,       "CAFE",     {255, 255, 170}, {0, 85, 0},
       true,  {0, 170, 85},  {255, 255, 255}, 0x5, CORN_FLAT,    NULL   },
    {132, 174, 140, F_TAN,        "BOOKS",    {85, 0, 85},     {255, 255, 170},
       false, {0, 0, 0},     {0, 0, 0},       0x0, CORN_PEAK,    NULL   },
    {174, 216, 136, F_CLAPBOARD,  "MARKET",   {255, 170, 0},   {85, 0, 0},
       true,  {0, 85, 170},  {255, 255, 255}, 0x2, CORN_DENTIL,  NULL   },
    {216, 259, 142, F_BRICK_DARK, "DINER",    {255, 255, 170}, {85, 0, 0},
       true,  {255, 85, 85}, {255, 255, 255}, 0x1, CORN_FLAT,    NULL   },
};

#elif defined(PBL_PLATFORM_EMERY)
// Five shops across 200. Roofs step 110/96/114/102/108.
static const Shop SHOPS[] = {
    {  0,  42, 110, F_CREAM,      "BAKERY",   {85, 0, 0},      {255, 255, 170},
       true,  {255, 85, 85}, {255, 255, 255}, 0x1, CORN_DENTIL,  NULL   },
    { 42,  84,  96, F_BRICK_RED,  "HARDWARE", {0, 0, 85},      {255, 255, 255},
       false, {0, 0, 0},     {0, 0, 0},       0x2, CORN_STEPPED, "FEED" },
    { 84, 122, 114, F_SAGE,       "CAFE",     {255, 255, 170}, {0, 85, 0},
       true,  {0, 170, 85},  {255, 255, 255}, 0x3, CORN_FLAT,    NULL   },
    {122, 158, 102, F_TAN,        "BOOKS",    {85, 0, 85},     {255, 255, 170},
       false, {0, 0, 0},     {0, 0, 0},       0x0, CORN_PEAK,    NULL   },
    {158, 199, 108, F_CLAPBOARD,  "MARKET",   {255, 170, 0},   {85, 0, 0},
       true,  {0, 85, 170},  {255, 255, 255}, 0x2, CORN_DENTIL,  NULL   },
};

#else
// Four shops across 144, with shorter names — "HARDWARE" does not fit in a
// 34px storefront, so the hardware store trades under TOOLS here. Roofs step
// 72/78/75/80, which is a tighter spread than the other two platforms because
// there is only 22px between the tallest cornice and the shortest.
static const Shop SHOPS[] = {
    {  0,  36,  72, F_CREAM,      "BAKERY",   {85, 0, 0},      {255, 255, 170},
       true,  {255, 85, 85}, {255, 255, 255}, 0x1, CORN_DENTIL,  NULL   },
    { 36,  70,  78, F_BRICK_RED,  "TOOLS",    {0, 0, 85},      {255, 255, 255},
       false, {0, 0, 0},     {0, 0, 0},       0x2, CORN_STEPPED, NULL   },
    { 70, 108,  75, F_SAGE,       "CAFE",     {255, 255, 170}, {0, 85, 0},
       true,  {0, 170, 85},  {255, 255, 255}, 0x3, CORN_FLAT,    NULL   },
    {108, 143,  80, F_CLAPBOARD,  "MARKET",   {255, 170, 0},   {85, 0, 0},
       true,  {0, 85, 170},  {255, 255, 255}, 0x2, CORN_PEAK,    NULL   },
};
#endif

#define SHOP_COUNT ((int)(sizeof(SHOPS) / sizeof(SHOPS[0])))

// Street furniture. Lampposts stand on the seams BETWEEN storefronts, where
// the only thing at globe height is two sign frames meeting — a post in the
// middle of a shop drops its globe onto the lettering.
//
// Trees share the seams, and the hydrant and mailbox stand by the doors: the
// middle of a shop window is where the holiday hearts, flags and wreaths hang,
// and a tree planted there hides them.
typedef struct { uint16_t x; uint8_t h; } LampSpec;
typedef struct { uint16_t x; uint8_t h, r; } TreeSpec;

#if defined(PBL_PLATFORM_GABBRO)
static const LampSpec LAMPS[] = {{44, 40}, {132, 40}, {216, 40}};
static const TreeSpec TREES[] = {{88, 32, 10}, {174, 32, 10}};
// No cars on the round face. Its street band only starts at y=232, and the
// sunrise/sunset row occupies y=216..236 across x=60..200 — exactly where the
// kerb is. Parked cars came out with the sun times printed through them, and
// there is nowhere else on a 260px circle to put them: below y=236 the chord
// has closed to the bezel. Trees, lamps, hydrant and mailbox carry the street.
#define HAS_CARS  0
#define HYDRANT_X 122
#define MAILBOX_X 206
#elif defined(PBL_PLATFORM_EMERY)
static const LampSpec LAMPS[] = {{42, 38}, {122, 38}, {196, 34}};
static const TreeSpec TREES[] = {{84, 28, 8}, {158, 26, 8}};
#define HAS_CARS  1
static const uint16_t CAR_X[] = {33, 100, 167};   // slot centres
#define HYDRANT_X 114
#define MAILBOX_X 186
#else
static const LampSpec LAMPS[] = {{36, 28}, {108, 28}};
static const TreeSpec TREES[] = {{71, 20, 6}, {3, 18, 6}};
#define HAS_CARS  1
static const uint16_t CAR_X[] = {34, 104};        // slot centres
#define HYDRANT_X 62
#define MAILBOX_X 132
#endif

#define LAMP_COUNT ((int)(sizeof(LAMPS) / sizeof(LAMPS[0])))
#define TREE_COUNT ((int)(sizeof(TREES) / sizeof(TREES[0])))

#if HAS_CARS
#define CAR_COUNT  ((int)(sizeof(CAR_X) / sizeof(CAR_X[0])))
#endif

// Returns the height consumed below the roofline.
static int draw_cornice(GContext *ctx, int x0, int x1, int y, Tone tone, int style) {
    RGB roof = ROOF_C[tone], rim = RIM_C[tone];
    int mid = (x0 + x1) / 2;

    if (style == CORN_STEPPED) {
        fill_rect(ctx, x0 - 1, y, x1 + 1, y + 3, roof);
        fill_rect(ctx, mid - 7, y - 4, mid + 7, y + 3, roof);
        frame_rect(ctx, mid - 7, y - 4, mid + 7, y - 1, rim);
        hline(ctx, x0 - 1, x1 + 1, y, rim);
        if (snow_on_ground()) hline(ctx, mid - 7, mid + 7, y - 5, SNOW);
        return 4;
    }
    if (style == CORN_PEAK) {
        fill_rect(ctx, x0 - 1, y, x1 + 1, y + 3, roof);
        for (int k = 0; k < 8; k++) {
            int hw = 10 - k;
            hline(ctx, mid - hw, mid + hw, y - k, roof);
            px(ctx, mid - hw, y - k, rim);
            px(ctx, mid + hw, y - k, rim);
        }
        if (snow_on_ground()) {
            for (int k = 0; k < 8; k++) {
                int hw = 10 - k;
                if (dither(mid - hw, y - k, 3)) px(ctx, mid - hw + 1, y - k, SNOW);
                if (dither(mid + hw, y - k, 3)) px(ctx, mid + hw - 1, y - k, SNOW);
            }
        }
        return 4;
    }
    if (style == CORN_DENTIL) {
        fill_rect(ctx, x0 - 1, y, x1 + 1, y + 2, roof);
        for (int x = x0; x <= x1; x += 3) {          // dentil teeth
            px(ctx, x, y + 3, roof);
            px(ctx, x + 1, y + 3, roof);
        }
        hline(ctx, x0 - 1, x1 + 1, y, rim);
        if (snow_on_ground()) hline(ctx, x0 - 1, x1 + 1, y - 1, SNOW);
        return 4;
    }
    fill_rect(ctx, x0 - 1, y, x1 + 1, y + 3, roof);
    hline(ctx, x0 - 1, x1 + 1, y, rim);
    if (snow_on_ground()) hline(ctx, x0 - 1, x1 + 1, y - 1, SNOW);
    return 4;
}

static void draw_upper_windows(GContext *ctx, int x0, int x1, int y0, int y1,
                               RGB wall, RGB dark_win, uint8_t lit_mask) {
    RGB trim = darken(wall);
    int span = x1 - x0;
    int n = (span >= 44) ? 3 : 2;
    const int pad = 5, gap = 5;
    int ww = (span - 2 * pad - (n - 1) * gap) / n;
    int wh = y1 - y0 - 4;
    if (wh > WIN_H_MAX) wh = WIN_H_MAX;
    int wy0 = y0 + 2;
    int wy1 = wy0 + wh;

    for (int i = 0; i < n; i++) {
        int wx0 = x0 + pad + i * (ww + gap);
        int wx1 = wx0 + ww - 1;
        fill_rect(ctx, wx0 - 1, wy0 - 1, wx1 + 1, wy1 + 1, trim);
        bool on = (lit_mask >> i) & 1;
        fill_rect(ctx, wx0, wy0, wx1, wy1, on ? LIT_WIN : dark_win);
        if (!on) {
            // Glass reflects sky down to about the sash bar and goes dark
            // below it. Filled flat, every window on the street is the same
            // rectangle and the row reads as tile, not architecture.
            fill_rect(ctx, wx0, wy0 + wh / 3, wx1, wy1, darken(dark_win));
        }
        hline(ctx, wx0, wx1, wy0 + wh / 3, trim);          // sash bar
        vline(ctx, (wx0 + wx1) / 2, wy0, wy1, trim);       // muntin
        hline(ctx, wx0 - 2, wx1 + 2, wy1 + 2, trim);       // stone sill
        if (on) hline(ctx, wx0 - 1, wx1 + 1, wy1 + 2, (RGB){170, 85, 0});
    }
}

static void draw_awning(GContext *ctx, int x0, int x1, int y0, int y1,
                        RGB a1, RGB a2, Tone tone) {
    if (tone == TONE_NIGHT) { a1 = darken(a1); a2 = darken(a2); }
    int depth = y1 - y0;
    for (int k = 0; k <= depth; k++) {
        int over = k / 3;                        // slopes outward as it drops
        int y = y0 + k;
        for (int x = x0 + 1 - over; x < x1 + over; x++) {
            px(ctx, x, y, (((x - x0) / 4) % 2 == 0) ? a1 : a2);
        }
    }
    int over = depth / 3;
    RGB hem = darken(a2), top = darken(a1);
    for (int x = x0 + 1 - over; x < x1 + over; x++) {
        int m = (x - x0) % 8;
        if (m >= 3 && m <= 5) px(ctx, x, y1 + 1, hem);     // scalloped valance
        px(ctx, x, y0, top);                               // shadow line
    }
}

static void draw_shopfront(GContext *ctx, int x0, int x1, int ground_y,
                           RGB wall, RGB trim, RGB dark_win, bool lit) {
    int y0 = ground_y - DISP_TOP, y1 = ground_y - BULK_H - 1;
    fill_rect(ctx, x0 + 1, y0 - 1, x1 - 1, ground_y, trim);
    RGB win = lit ? LIT_WIN : dark_win;

    const int door_w = DOOR_W;
    int dx = x1 - 4 - door_w;

    fill_rect(ctx, x0 + 3, y0, dx - 3, y1, win);
    if (!lit) {
        // Unlit glass catches the sky: two slanting glints across the window.
        RGB glint = lighten(dark_win);
        for (int k = 0; k < 8; k++) {
            px(ctx, x0 + 11 - k, y0 + 1 + k, glint);
            if (k < 5) px(ctx, x0 + 14 - k, y0 + 1 + k, glint);
        }
    }
    for (int mx = x0 + 12; mx < dx - 3; mx += MULLION_STEP) vline(ctx, mx, y0, y1, trim);
    frame_rect(ctx, x0 + 2, y0 - 1, dx - 2, y1 + 1, darken(trim));
    if (lit) hline(ctx, x0 + 2, dx - 2, y1 + 2, (RGB){170, 85, 0});

    fill_rect(ctx, dx, y0, dx + door_w, ground_y - 1, trim);
    fill_rect(ctx, dx + 1, y0 + 1, dx + door_w - 1, y0 + 11, win);
    hline(ctx, dx + 1, dx + door_w - 1, y0 + 5, trim);
    px(ctx, dx + door_w - 2, y0 + 15, (RGB){255, 255, 85});

    fill_rect(ctx, x0 + 2, ground_y - BULK_H, x1 - 2, ground_y - 1, darken(wall));
    hline(ctx, x0 + 2, x1 - 2, ground_y - BULK_H, trim);
}

static void draw_shop(GContext *ctx, const Shop *s, Tone tone,
                      uint8_t lit_mask, bool shop_lit) {
    RGB wall = FACADE[s->facade][tone];
    RGB trim = darken(wall);
    RGB rim = RIM_C[tone];
    RGB dark_win = DARK_WIN[tone];
    int x0 = s->x0, x1 = s->x1, roof = s->roof;

    fill_rect(ctx, x0, roof, x1, GROUND_Y, wall);
    // Scattered darker bricks, two pixels each on a running bond. A full grid
    // of mortar lines at this scale turns the whole wall to noise.
    if (s->facade == F_BRICK_RED || s->facade == F_BRICK_DARK) {
        for (int y = roof + 6; y < GROUND_Y - BELT; y += 3) {
            for (int x = x0 + 2 + ((y / 3) & 1) * 2; x < x1 - 2; x += 4) {
                if (hash3(x, y, 3) < 56) hline(ctx, x, x + 1, y, trim);
            }
        }
    }

    int cap = draw_cornice(ctx, x0, x1, roof, tone, s->cornice);

    // --- upper storey ---
    int up_top = roof + cap + 2;
    int up_bot = GROUND_Y - BELT - 1;
    if (up_bot - up_top >= UPPER_MIN) {
        if (s->ghost && up_bot - up_top >= UPPER_MIN + 10) {
            draw_text_ghost(ctx, s->ghost, (x0 + x1) / 2, up_top + 2, lighten(wall));
            up_top += 10;
        }
        draw_upper_windows(ctx, x0, x1, up_top, up_bot, wall, dark_win, lit_mask);
    }

    // --- belt course + sign board ---
    hline(ctx, x0 + 1, x1 - 1, GROUND_Y - BELT, trim);
    hline(ctx, x0 + 1, x1 - 1, GROUND_Y - BELT + 1, trim);

    // Signs stay lit around the clock in a town this size — a dark board at
    // night just reads as a hole in the wall.
    //
    // Only boards with LIGHT lettering get darkened after dark, which turns
    // them into glowing letters on black. Darkening a board that carries dark
    // lettering collapses the contrast instead: MARKET's dark red on orange
    // became unreadable brown-on-brown. Those boards stay bright, and read as
    // an illuminated sign — which is what they would be.
    RGB sign_bg = (tone == TONE_NIGHT && is_light(s->sign_fg))
                  ? darken(s->sign_bg) : s->sign_bg;
    int sy0 = GROUND_Y - SIGN_TOP, sy1 = GROUND_Y - SIGN_BOT;
    fill_rect(ctx, x0 + 2, sy0, x1 - 2, sy1, sign_bg);
    frame_rect(ctx, x0 + 2, sy0, x1 - 2, sy1, darken(sign_bg));
    draw_text_centered(ctx, s->name, (x0 + x1) / 2, sy0 + 4, s->sign_fg,
                       darken(sign_bg));

    if (s->has_awning) {
        draw_awning(ctx, x0, x1, GROUND_Y - AWN_TOP, GROUND_Y - DISP_TOP - 1,
                    s->awn_a, s->awn_b, tone);
    }

    draw_shopfront(ctx, x0, x1, GROUND_Y, wall, trim, dark_win, shop_lit);

    // The rims go on last: they are the line that keeps two neighbours sharing
    // a brick tone from melting into one wall.
    vline(ctx, x0, roof, GROUND_Y, rim);
    vline(ctx, x1, roof, GROUND_Y, rim);
}

// ============================================================================
// DRAWING: STREET FURNITURE
// ============================================================================


// The scrolled crossbar is what makes this read as cast iron rather than as an
// antenna, but below about 26px tall the arms land level with the globe and
// the whole thing turns into a crucifix, so short posts drop it.
static void draw_lamppost(GContext *ctx, int x, int ground_y, int h, bool on) {
    int top_y = ground_y - h;
    vline(ctx, x, top_y, ground_y, BLACK);
    hline(ctx, x - 2, x + 2, ground_y, BLACK);
    hline(ctx, x - 3, x + 3, ground_y - 1, BLACK);
    if (h >= 26) {
        hline(ctx, x - 4, x + 4, top_y + 7, BLACK);
        px(ctx, x - 5, top_y + 8, BLACK);
        px(ctx, x + 5, top_y + 8, BLACK);
    }
    fill_rect(ctx, x - 1, top_y, x + 1, top_y + 2, BLACK);
    disc(ctx, x, top_y - 2, 2, on ? (RGB){255, 255, 170} : (RGB){170, 170, 170});
    px(ctx, x, top_y - 5, BLACK);
    if (on) {
        for (int dy = -7; dy <= 7; dy++) {
            for (int dx = -7; dx <= 7; dx++) {
                int d = dx * dx + dy * dy;
                if (d > 6 && d <= 42 && dither(x + dx, top_y + dy, 1)) {
                    px(ctx, x + dx, top_y - 2 + dy, (RGB){255, 255, 85});
                }
            }
        }
    }
}

static void draw_tree(GContext *ctx, int x, int ground_y, int h, int r, Tone tone) {
    RGB trunk = (tone == TONE_DAY || tone == TONE_DULL) ? (RGB){85, 85, 0} : BLACK;

    if (trees_are_bare()) {
        // Winter: a bare silhouette, kept inside the summer crown's height.
        // Branches reaching any higher scratch through the shop names.
        int top = ground_y - h, fork = top + r + 4;
        vline(ctx, x, top + 2, ground_y, trunk);
        vline(ctx, x + 1, fork, ground_y, trunk);
        for (int k = 1; k < r; k++) {
            px(ctx, x - k, fork - k, trunk);
            px(ctx, x + k, fork - 2 - k, trunk);
            if (k > r / 2) {                              // forked twigs
                px(ctx, x - r / 2, fork - k - 1, trunk);
                px(ctx, x + r / 2, fork - 3 - k, trunk);
            }
            if (snow_on_ground() && (k & 1)) {
                px(ctx, x - k, fork - k - 1, SNOW);
                px(ctx, x + k, fork - 3 - k, SNOW);
            }
        }
        return;
    }

    RGB dark = TREE_DARK[s_season][tone];
    RGB lit = TREE_LIT[s_season][tone];
    int cy = ground_y - h + r;
    vline(ctx, x, cy, ground_y, trunk);
    vline(ctx, x + 1, cy + 4, ground_y, trunk);
    disc(ctx, x, cy - 1, r, dark);
    for (int dy = -r; dy <= 0; dy++) {
        int hw = disc_hw(r, dy);
        for (int dx = -hw + 1; dx < hw - 1; dx++) {
            if (hash3(x + dx, dy, 7) > 128) px(ctx, x + dx, cy - 1 + dy, lit);
        }
    }
    for (int dx = -r; dx <= r; dx++) {                     // crown silhouette
        int hw = disc_hw(r, dx);
        px(ctx, x + dx, cy - 1 - hw, BLACK);
    }
}

static void draw_hydrant(GContext *ctx, int x, int ground_y, Tone tone) {
    RGB c = (tone == TONE_NIGHT) ? (RGB){170, 0, 0} : (RGB){255, 85, 85};
    fill_rect(ctx, x, ground_y - 6, x + 3, ground_y - 1, c);
    px(ctx, x - 1, ground_y - 4, c);
    px(ctx, x + 4, ground_y - 4, c);
    hline(ctx, x + 1, x + 2, ground_y - 7, c);
}

static void draw_mailbox(GContext *ctx, int x, int ground_y, Tone tone) {
    RGB c = (tone == TONE_DAY || tone == TONE_DULL)
            ? (RGB){0, 85, 170} : (RGB){0, 0, 85};
    fill_rect(ctx, x, ground_y - 9, x + 8, ground_y - 3, c);
    for (int k = 0; k < 3; k++) hline(ctx, x + k, x + 8 - k, ground_y - 10 - k, c);
    vline(ctx, x + 2, ground_y - 3, ground_y, BLACK);
    vline(ctx, x + 6, ground_y - 3, ground_y, BLACK);
}

// ============================================================================
// DRAWING: THE STREET
// ============================================================================


static void draw_street(GContext *ctx, Tone tone) {
    RGB walk = snow_on_ground() ? (RGB){255, 255, 255} : SIDEWALK_C[tone];
    fill_rect(ctx, 0, GROUND_Y, SCREEN_W - 1, STREET_Y - 1, walk);
    hline(ctx, 0, SCREEN_W - 1, STREET_Y - 1, CURB_C[tone]);
    fill_rect(ctx, 0, STREET_Y, SCREEN_W - 1, SCREEN_H - 1, STREET_C[tone]);
    for (int x = 24; x < SCREEN_W; x += 34) {              // slab joints
        vline(ctx, x, GROUND_Y + 1, STREET_Y - 2, CURB_C[tone]);
    }
    for (int x = 2; x < SCREEN_W; x += 16) {               // centre line
        hline(ctx, x, x + 7, 218, LANE_C[tone]);
    }
}

// ============================================================================
// NIGHT LIGHTING
// ============================================================================
//
// The first build lit windows on a binary "dark outside = everything on", so
// 03:00 looked exactly like 20:00. A real small town is dark by midnight. Two
// independent things are modelled, because they answer different questions:
//
//   DISPLAY GLASS  = is the shop OPEN?    wall-clock trading hours
//   UPPER WINDOWS  = is anyone HOME?      the flats above, on their own curve
//
// Both only draw once it is actually dark, and darkness comes from the real
// sun, so the lit hours shorten in summer and stretch in winter for free.
//
// Trading hours are wall-clock ON PURPOSE. A cafe opens at six because that is
// when cafes open, not because it is fifty minutes before sunrise — and in
// December that distinction is over an hour.
//
// The stagger matters as much as the curve: a row going dark all at once reads
// as a power cut, so every flat has its own off-minute, and the one over the
// cafe burns until 03:00 so the small hours are not completely dead.

#define HM(h, m) ((h) * 60 + (m))

typedef struct {
    uint16_t opens, closes;      // display glass: trading hours
    uint8_t  flat_count;
    uint8_t  flat_win[2];        // which upper window
    uint16_t flat_off[2];        // and the minute it goes dark
} ShopLight;

// Indexed to match SHOPS[]. Basalt has four shops and drops BOOKS, so this is
// keyed off the sign name at build time rather than assumed positional.
static const ShopLight SHOP_LIGHTS[] = {
#if defined(PBL_PLATFORM_GABBRO)
    /* BAKERY   */ {HM(4,30),  HM(17,0), 1, {0, 0}, {HM(21,30), 0}},
    /* HARDWARE */ {HM(8,0),   HM(18,0), 1, {1, 0}, {HM(23,0),  0}},
    /* CAFE     */ {HM(6,0),   HM(21,0), 2, {0, 1}, {HM(22,30), HM(3,0)}},
    /* BOOKS    */ {HM(10,0),  HM(18,0), 0, {0, 0}, {0, 0}},
    /* MARKET   */ {HM(7,0),   HM(21,0), 1, {1, 0}, {HM(23,30), 0}},
    /* DINER    */ {HM(6,0),   HM(22,0), 1, {0, 0}, {HM(23,0),  0}},
#elif defined(PBL_PLATFORM_EMERY)
    /* BAKERY   */ {HM(4,30),  HM(17,0), 1, {0, 0}, {HM(21,30), 0}},
    /* HARDWARE */ {HM(8,0),   HM(18,0), 1, {1, 0}, {HM(23,0),  0}},
    /* CAFE     */ {HM(6,0),   HM(21,0), 2, {0, 1}, {HM(22,30), HM(3,0)}},
    /* BOOKS    */ {HM(10,0),  HM(18,0), 0, {0, 0}, {0, 0}},
    /* MARKET   */ {HM(7,0),   HM(21,0), 1, {1, 0}, {HM(23,30), 0}},
#else
    /* BAKERY   */ {HM(4,30),  HM(17,0), 1, {0, 0}, {HM(21,30), 0}},
    /* TOOLS    */ {HM(8,0),   HM(18,0), 1, {1, 0}, {HM(23,0),  0}},
    /* CAFE     */ {HM(6,0),   HM(21,0), 2, {0, 1}, {HM(22,30), HM(3,0)}},
    /* MARKET   */ {HM(7,0),   HM(21,0), 1, {1, 0}, {HM(23,30), 0}},
#endif
};

// Indexed in lockstep with SHOPS[], so a length mismatch is an out-of-bounds
// read rather than a visual glitch. Caught at compile time instead.
_Static_assert(sizeof(SHOP_LIGHTS) / sizeof(SHOP_LIGHTS[0]) == SHOP_COUNT,
               "SHOP_LIGHTS must have one entry per shop in SHOPS[]");

// Two separate questions, and conflating them is what left the row dark at
// dusk. "Is the sun down?" governs the lamps and the flats above the shops.
// "Do you need the light on?" also covers a wet afternoon, and governs the
// display glass.
//
// Dusk counts as dark. The old test was a bare sunrise..sunset window, so the
// street stayed unlit through the whole half-hour of dusk ramp and then
// everything snapped on at once the minute the sun set — including the
// lampposts, despite this face having always claimed they light at dusk.
static bool is_dark_now(SkyPhase phase) {
    return phase != PHASE_DAY;
}

// Rain, snow, a thunderstorm and heavy overcast all put the sky down
// get_sky_colors()'s grey ramp, and a shop trading under that sky with its
// windows unlit reads as shut rather than as open on a dull day.
static bool is_gloomy(WeatherCat cat) {
    return cat == WCAT_CLOUDY || cat == WCAT_RAIN
        || cat == WCAT_SNOW || cat == WCAT_STORM;
}

// The weather as the scene is actually drawing it, from the globals. The
// render pass has this in hand already; this exists so the holiday dressing
// can ask the same question without threading `cat` through six signatures.
static WeatherCat current_cat(void) {
    return effective_category(weather_category(s_weather_code),
                              cloud_cover_pct(s_weather_code));
}

// Anything that would be switched on indoors: dark outside, or dim enough
// that it may as well be.
static bool lights_wanted(SkyPhase phase) {
    return phase != PHASE_DAY || is_gloomy(current_cat());
}

static bool shop_is_open(int i, int cur_min) {
    const ShopLight *L = &SHOP_LIGHTS[i];
    return cur_min >= L->opens && cur_min < L->closes;
}

// A flat is lit from sunset until its own off-minute, which usually wraps past
// midnight — hence the window test rather than a plain comparison.
static uint8_t flat_mask(int i, int cur_min, int sunset) {
    const ShopLight *L = &SHOP_LIGHTS[i];
    uint8_t mask = 0;
    for (int k = 0; k < L->flat_count; k++) {
        int span = ((int)L->flat_off[k] - sunset + 1440) % 1440;
        int since = (cur_min - sunset + 1440) % 1440;
        if (since <= span) mask |= (uint8_t)(1u << L->flat_win[k]);
    }
    return mask;
}

// ============================================================================
// VEHICLES
// ============================================================================
//
// Sprites are rows of characters, one character per pixel, the same format the
// Pixel City fly-bys use. The art lives in mockups/vehicles.py and is written
// in here by tools/gen_vehicle_tables.py — never edit the tables by hand, or
// the mock-ups stop being a preview of what the watch draws.
//
// Variants come from RECOLOURING rather than more art: civilian bodies carry
// 'A'/'a' palette slots and a colourway swaps them, so one sedan sprite is
// eight different cars. Service vehicles have no slots and must not be
// recoloured — a green ambulance is worse than no variety at all.
//
// Sized against the shop doors: a car is 13 rows to a door's 21, a truck 17-19.
// Vehicles stand on STREET_Y - 1, because the sunrise/sunset row sits straight
// across the road below that and would cover their wheels; they grow UP, in
// front of the shop glass, not down.

#define VW_ANY      1
#define VW_DAY      2
#define VW_WINTER   4
#define VW_HOLIDAY  8

typedef struct {
    const char *const *rows;
    uint8_t w, h;
    uint16_t weight;
    uint8_t when;
    uint16_t ways_mask;      // 0 = fixed art, never recoloured
    bool park;               // plausible at the kerb, not just driving past
} Vehicle;

// ==== VEHICLE TABLES (generated by tools/gen_vehicle_tables.py) ====

// Body colourways. A vehicle's ways_mask selects which of these it may
// wear; mask 0 means fixed art that must never be recoloured.
static const RGB VEH_WAYS[][2] = {
    {{255,  0,  0}, {170,  0,  0}},   // red
    {{  0, 85,170}, {  0,  0,170}},   // blue
    {{255,255,255}, {170,170,170}},   // white
    {{  0,170,  0}, {  0, 85,  0}},   // green
    {{255,170, 85}, {170, 85,  0}},   // tan
    {{170,170,170}, { 85, 85, 85}},   // grey
    {{ 85, 85, 85}, {  0,  0,  0}},   // black
    {{ 85,170,170}, {  0, 85, 85}},   // teal
    {{170,  0,  0}, { 85,  0,  0}},   // maroon
    {{255,255,170}, {170,170, 85}},   // cream
};
#define VEH_WAY_COUNT 10

static const char *const VEH_SEDAN[] = {
    "............HHHHHHHHHH............",
    "..........ACCCCCCACCCCA...........",
    ".........ACWCCCCCACCCCCCA.........",
    "........ACWCCCCCCACCCCCCCCA.......",
    "..HHHHHHHHHHHHHHHHHHHHHHHHHHHHHH..",
    ".AAAAAAAAAAAAAAAAaAAAAAAAAAAAAAAA.",
    "LLAAAAKKKAAAAAAAAaASSAAAAKKKAAAArr",
    "AAAAAKKKKKAAAAAAAaAAAAAAKKKKKAAAAA",
    "SSAAKKGGGKKAAAAAAaAAAAAKKGGGKKAASS",
    ".aaaKKGWGKKaaaaaaaaaaaaKKGWGKKaaa.",
    "..ggKKGGGKKggggggggggggKKGGGKKgg..",
    ".....KKKKK..............KKKKK.....",
    "......KKK................KKK......",
};
static const char *const VEH_PICKUP[] = {
    "....................................",
    "........HHHHHHHHH...................",
    ".......CWCCCACCCCA..................",
    ".......WCCCCACCCCA..................",
    "......CCCCCCACCCCA..................",
    ".....CACCCCCACCCCA..................",
    ".HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH",
    "AAAAAAAAAAAAaAAAAAAAAAAAAAAAAAAAAAAA",
    "LLAAAAKKKAAAaASSAAaaaaaaaaaKKKaaaarr",
    "AAAAAKKKKKAAaAAAAAaaaaaaaaKKKKKaaaAA",
    "AAAAKKGGGKKAaAAAAAaaaaaaaKKGGGKKaaAA",
    "SSSAKKGWGKKAaAAAAAAAAAAAAKKGWGKKASSS",
    ".aaaKKGGGKKaaaaaaaaaaaaaaKKGGGKKaaa.",
    ".....KKKKK................KKKKK.....",
    "......KKK..................KKK......",
};
static const char *const VEH_HATCHBACK[] = {
    "..........HHHHHHHHHHHH......",
    "........ACCCCCCACCCCCCA.....",
    ".......ACWCCCCCACCCCCCCA....",
    "......ACWCCCCCCACCCCCCCCCA..",
    "..HHHHHHHHHHHHHHHHHHHHHHHH..",
    ".AAAAAAAAAAAAAAaAAAAAAAAAAA.",
    "LLAAAKKKAAAAAAAaASSAKKKAAArr",
    "AAAAKKKKKAAAAAAaAAAKKKKKAAAA",
    "SSAKKGGGKKAAAAAaAAKKGGGKKASS",
    ".aaKKGWGKKaaaaaaaaKKGWGKKaa.",
    "..gKKGGGKKggggggggKKGGGKKg..",
    "....KKKKK..........KKKKK....",
    ".....KKK............KKK.....",
};
static const char *const VEH_WAGON[] = {
    "...........HgggggggggggggggggggH..",
    ".........ACCCCCCACCCCCCCACCCCCCA..",
    "........ACWCCCCCACCCCCCCACCCCCCA..",
    ".......ACWCCCCCCACCCCCCCACCCCCCCA.",
    "..HHHHHHHHHHHHHHHHHHHHHHHHHHHHHH..",
    ".AAAAAAAAAAAAAAAaAAAAAAAAAAAAAAAA.",
    "LLAAAAKKKAAAAAAAaASSAAAAAKKKAAAArr",
    "AAAAAKKKKKAAAAAAaAAAAAAAKKKKKAAAAA",
    "SSAAKKGGGKKAAAAAaAAAAAAKKGGGKKAASS",
    ".aaaKKGWGKKaaaaaaaaaaaaKKGWGKKaaa.",
    "..ggKKGGGKKggggggggggggKKGGGKKgg..",
    ".....KKKKK..............KKKKK.....",
    "......KKK................KKK......",
};
static const char *const VEH_PANEL_VAN[] = {
    ".....HHHHHHHHHHHHHHHHHHHHHHHHHHHH.",
    "....AAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
    "....ACWCCCAaAAAAAAAAAAAAAAAAAAAAAA",
    "...AAWCCCCAaAAAAAAAAAAAAAAAAAAAAAA",
    "...ACCCCCCAaAAGGGGGGGGGGGGGGGGGAAA",
    "...CCCCCCCAaAAGWWWWWWWWWWWWWWWGAAA",
    "..ACCCCCCCAaAAGGGGGGGGGGGGGGGGGAAA",
    "..AAAAAAAAAaAAGWWWWWWWWWWWGGGGGAAA",
    "AAAAAAAAAAAaAAGGGGGGGGGGGGGGGGGAAA",
    "LLAAAAAAAAAaAAGGGGGGGGGGGGGGGGGArr",
    "AAAAAAKKKAAaAAAAAAAAAAAAAKKKAAAAAA",
    "AAAAAKKKKKAaAAAAAAAAAAAAKKKKKAAAAA",
    "AAAAKKGGGKKaAAAAAAAAAAAKKGGGKKAAAA",
    "SSAAKKGWGKKAAAAAAAAAAAAKKGWGKKAAAA",
    ".aaaKKGGGKKaaaaaaaaaaaaKKGGGKKaaaa",
    ".....KKKKK..............KKKKK.....",
    "......KKK................KKK......",
};
static const char *const VEH_LOADED_PICKUP[] = {
    "........................TTTTT.......",
    "........HHHHHHHHH....TTTTTTOTTTT....",
    ".......CWCCCACCCCA...TTTTOTTTTOT....",
    ".......WCCCCACCCCA.TTTTOTTTTTTTTTT..",
    "......CCCCCCACCCCA.TTOTTTTTTTOTTTT..",
    ".....CACCCCCACCCCA.TTTTTTTTTTTTTOT..",
    ".HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH",
    "AAAAAAAAAAAAaAAAAAAAAAAAAAAAAAAAAAAA",
    "LLAAAAKKKAAAaASSAAaaaaaaaaaKKKaaaarr",
    "AAAAAKKKKKAAaAAAAAaaaaaaaaKKKKKaaaAA",
    "AAAAKKGGGKKAaAAAAAaaaaaaaKKGGGKKaaAA",
    "SSSAKKGWGKKAaAAAAAAAAAAAAKKGWGKKASSS",
    ".aaaKKGGGKKaaaaaaaaaaaaaaKKGGGKKaaa.",
    ".....KKKKK................KKKKK.....",
    "......KKK..................KKK......",
};
static const char *const VEH_MAIL_TRUCK[] = {
    "....WWWWWWWWWWWWWWWWWWWWWWWWW.",
    "...WWWWWWWWWWWWWWWWWWWWWWWWWWW",
    "...WCWCCCCWGWWWWWWWWWWWWWWWWWW",
    "...WWCCCCCWGWWWbbbbbbWWWWWWWWW",
    "...CCCCCCCWGWWWbWWWbbbbWWWWWWW",
    "..CCCCCCCCWGWWWbbbbbbWWWWWWWWW",
    "..CCCCCCCCWGWWWbbbbbbWWWWWWWWW",
    ".WWWWWWWWWWGWWWWWWWWWWWWWWWWWW",
    "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
    "RRRRRRRRRRRRRRRRRRRRRRRRRRRRRR",
    "LLWWWKKKWWWGWWWWWWWWWWKKKWWWWW",
    "WWWWKKKKKWWGWWWWWWWWWKKKKKWWrr",
    "WWWKKGGGKKWGWWWWWWWWKKGGGKKWWW",
    "SSWKKGWGKKWWWWWWWWWWKKGWGKKWWW",
    ".GGKKGGGKKGGGGGGGGGGKKGGGKKGG.",
    "....KKKKK............KKKKK....",
    ".....KKK..............KKK.....",
};
static const char *const VEH_SCHOOL_BUS[] = {
    "..WWROWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWORWW.",
    ".YYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYY",
    ".YCWCCYYWCCCYWCCCYWCCCYWCCCYWCCCYWCCCYWCCCYY",
    ".YWCCCYYCCCCYCCCCYCCCCYCCCCYCCCCYCCCCYCCCCYY",
    ".YCCCCYYCCCCYCCCCYCCCCYCCCCYCCCCYCCCCYCCCCYY",
    ".YCCCCYYCCCCYCCCCYCCCCYCCCCYCCCCYCCCCYCCCCYY",
    ".YCCCCYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYY",
    "YOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOO",
    "KKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKK",
    "LLYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYrr",
    "YYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYY",
    "KKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKK",
    "YYYYYYKKKKKYYYYYYYYYYYYYYYYYYYYYYKKKKKYYYYYY",
    "ggYYYKKGGGKKYYYYYYYYYYYYYYYYYYYYKKGGGKKYYYgg",
    ".ggggKKGWGKKggggggggggggggggggggKKGWGKKgggg.",
    ".....KKGGGKK....................KKGGGKK.....",
    "......KKKKK......................KKKKK......",
    ".......KKK........................KKK.......",
};
static const char *const VEH_BOX_TRUCK[] = {
    "...........HHHHHHHHHHHHHHHHHHHHHHHHHHHHH",
    "...........aAAAAAAAAAAAAAAAAAAAAAAAAAAAa",
    "...........aAAAAAAAAAAAAAAAAAAAAAAAAAAAa",
    "...........aAAAAAAAAAAAAAAAAAAAAAAAAAAAa",
    "...AAAAAAAAaAAAAAAAAAAAAAAAAAAAAAAAAAAAa",
    "...AAAAAAAAaAAAaaaaaaaaaaaaaaaaaaaaaAAAa",
    "...ACWCCCAAaAAAaAAAAAAAAAAAAAAAAAAAaAAAa",
    "...CWCCCCAAaAAAaaaaaaaaaaaaaaaaaaaaaAAAa",
    "..CCCCCCCAAaAAAaaaaaaaaaaaaaaaaaaaaaAAAa",
    ".ACCCCCCCAAaAAAAAAAAAAAAAAAAAAAAAAAAAAAa",
    ".AAAAAAAAAAaAAAAAAAAAAAAAAAAAAAAAAAAAAAa",
    "LLAAAAAAAAAaAAAAAAAAAAAAAAAAAAAAAAAAAAAa",
    "AAAAAKKKAAAaAAAAAAAAAAAAAAAAAAAKKKAAAAAa",
    "AAAAKKKKKAAaAAAAAAAAAAAAAAAAAAKKKKKAAAAa",
    "SSSKKGGGKKgggggggggggggggggggKKGGGKKggrr",
    "...KKGWGKKgggggggggggggggggggKKGWGKKggg.",
    "...KKGGGKK...................KKGGGKK....",
    "....KKKKK.....................KKKKK.....",
    ".....KKK.......................KKK......",
};
static const char *const VEH_POLICE_CRUISER[] = {
    "..............RRR.BBB.............",
    "..............RRRgBBB.............",
    "............WWWWWWWWWW............",
    "..........WCCCCCCWCCCCW...........",
    ".........WCWCCCCCWCCCCCCW.........",
    "........WCWCCCCCCWCCCCCCCCW.......",
    "..WWWWWWWWWWWWWWWWWWWWWWWWWWWWWW..",
    ".WWWWWWWWbbbbbbbbKbbbbbbWWWWWWWWW.",
    "LLWWWWKKKbbbWWWbbKbSSbbbWKKKWWWWrr",
    "WWWWWKKKKKbbbbbbbKbbbbbbKKKKKWWWWW",
    "SSWWKKGGGKKbbbbbbKbbbbbKKGGGKKWWSS",
    ".GGGKKGWGKKGGGGGGGGGGGGKKGWGKKGGG.",
    "..ggKKGGGKKggggggggggggKKGGGKKgg..",
    ".....KKKKK..............KKKKK.....",
    "......KKK................KKK......",
};
static const char *const VEH_TRACTOR[] = {
    "...............HHHHHHHHHHHH...",
    ".......gg.....AAAAAAAAAAAAAA..",
    "........g.......ACWCCCCCCA....",
    "........g.......AWCCCCCCCA....",
    "........g.......ACCCCCCCCA....",
    "........g.......ACCCCCCCCA....",
    "........g.......ACCCCCCCCA....",
    "...HHHHHHHHHHHHHA...KKKKKA....",
    "..AAAAAAAAAAAAAAAAKKKKKKKKKA..",
    "..LLaaaaaaaaAAAAAKKKKKKKKKKK..",
    "..AAaaaaaaaaAAAAAKKKYYYYYKKK..",
    "..AKKKKKAAAAAAAAKKKYYYYYYYKKK.",
    "..KKKKKKKaaaaaaaKKKYYYKYYYKKK.",
    "..KKYYYKKaaaaaaaKKKYYYYYYYKKK.",
    "..KKYKYKK........KKKYYYYYKKK..",
    "..KKYYYKK........KKKKKKKKKKK..",
    "..KKKKKKK.........KKKKKKKKK...",
    "...KKKKK............KKKKK.....",
};
static const char *const VEH_SHERIFF_SUV[] = {
    ".............RRR.BBB..............",
    ".............RRRgBBB..............",
    ".........WWWWWWWWWWWWWWWWWWWWWWW..",
    ".......WCWCCCCCWCWCCCCCWCWCCCCCCWW",
    ".......CCCCCCCCWCCCCCCCWCCCCCCCCWW",
    "......CCCCCCCCCWCCCCCCCWCCCCCCCCWW",
    ".....CCCCCCCCCCWCCCCCCCWCCCCCCCCWW",
    ".WWWWWWWWWWWWWWGWWWWWWWGWWWWWWWWWW",
    "WWWWWWWWWWWWWWWGWWWWWWWGWWWWWWWWWW",
    "LLnnnnnnnnYYYnnGnnnnnnnGnnnnnnnnrr",
    "nnnnnnKKKnYYYnnGnnnnnnnGnKKKnnnnnn",
    "WWWWWKKKKKWWWWWGWWWWWWWGKKKKKWWWWW",
    "WWWWKKGGGKKWWWWGWWWWWWWKKGGGKKWWWW",
    "SSWWKKGWGKKWWWWWWWWWWWWKKGWGKKWWSS",
    ".GGGKKGGGKKGGGGGGGGGGGGKKGGGKKGGG.",
    ".....KKKKK..............KKKKK.....",
    "......KKK................KKK......",
};
static const char *const VEH_SHORT_BUS[] = {
    "......WWROWWWWWWWWWWWWWWWWWORWW.",
    ".....YYYYYYYYYYYYYYYYYYYYYYYYYYY",
    ".....YCWCCYYWCCCYWCCCYWCCCYWCCCY",
    ".....YWCCCYYCCCCYCCCCYCCCCYCCCCY",
    "...gggCCCCYYCCCCYCCCCYCCCCYCCCCY",
    "...gggCCCCYYCCCCYCCCCYCCCCYCCCCY",
    "...gggCCCCYYYYYYYYYYYYYYYYYYYYYY",
    "YYYYYOOOOOOOOOOOOOOOOOOOOOOOOOOO",
    "KKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKK",
    "LLYYYYYYYYYYYYYYYYYYYYYYYYYYYYrr",
    "YYYYYYYYYYYYYYYYYYYYYYYYYYYYYYYY",
    "KKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKK",
    "YYYYKKKKKYYYYYYYYYYYYYKKKKKYYYYY",
    "ggYKKGGGKKYYYYYYYYYYYKKGGGKKYYgg",
    ".ggKKGWGKKgggggggggggKKGWGKKggg.",
    "...KKGGGKK...........KKGGGKK....",
    "....KKKKK.............KKKKK.....",
    ".....KKK...............KKK......",
};
static const char *const VEH_CAMPER[] = {
    "..HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH.",
    ".AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
    "AAAAAAAAAAAACWCCCCCAAaaaaAACWCCCCCCCAAAA",
    "AAAAAAAAAAAACCCCCCCAAaCCaAACCCCCCCCCAAAA",
    "...CWCCCAAAACCCCCCCAAaCCaAACCCCCCCCCAAAA",
    "...CCCCCAAAACCCCCCCAAaCCaAACCCCCCCCCAAAA",
    ".AACCCCCAAAAAAAAAAAAAaaaaAAAAAAAAAAAAAAA",
    "AAAAAAAAAAAAAAAAAAAAAaaaaAAAAAAAAAAAAAAA",
    "TTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTT",
    "LLAAAAAAAAAAAAAAAAAAAaaaaOOOOOOOOOOOOOOO",
    "AAAAAAKKKAAAAAAAAAAAAaaaaAAAAAKKKAAAAArr",
    "AAAAAKKKKKAAAAAAAAAAAaaaaAAAAKKKKKAAAAAA",
    "SSAAKKGGGKKAAAAAAAAAAAAAAAAAKKGGGKKAAAAA",
    ".aaaKKGWGKKaaaaaaaaaaaaaaaaaKKGWGKKaaaa.",
    "....KKGGGKK.................KKGGGKK.....",
    ".....KKKKK...................KKKKK......",
    "......KKK.....................KKK.......",
};
static const char *const VEH_AMBULANCE[] = {
    "..............RRR.BBB................",
    "..............RRRgBBB................",
    "............WWWWWWWWWWWWWWWWWWWWWWWWW",
    "............GWWWWWWWWWWRRRWWWWWWWWWWW",
    "...WWWWWWWWWGWWWWWWWWWWRRRWWWWCWCCCWW",
    "...WWWWWWWWWGWWWWWWWWRRRRRRRWWCCCCCWW",
    "...WCWCCCCWWGWWWWWWWWRRRRRRRWWCCCCCWW",
    "...CWCCCCCWWGWWWWWWWWRRRRRRRWWCCCCCWW",
    "..CCCCCCCCWWGWWWWWWWWWWRRRWWWWWWWWWWW",
    ".WCCCCCCCCWWGWWWWWWWWWWRRRWWWWWWWWWWW",
    "RRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRR",
    "RRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRR",
    "LLWWWWKKKWWWGWWWWWWWWWWWWWWKKKWWWWWrr",
    "WWWWWKKKKKWWGWWWWWWWWWWWWWKKKKKWWWWWW",
    "SSSWKKGGGKKWWWWWWWWWWWWWWKKGGGKKWWWWW",
    ".GGGKKGWGKKGGGGGGGGGGGGGGKKGWGKKGGGG.",
    "....KKGGGKK..............KKGGGKK.....",
    ".....KKKKK................KKKKK......",
    "......KKK..................KKK.......",
};
static const char *const VEH_TOW_TRUCK_BOOM[] = {
    "................................SS....",
    "..............................SSgg....",
    "......OOO...................SSS.gg....",
    "...TTTTTTTTTTTT...........SSS...gg....",
    "...TTTTTTTTTTTT.........SSS.....gg....",
    "...TCWCCCCCCTTT.......SSS.......gg....",
    "...CWCCCCCCCTTT.....SSS........KK.....",
    "..CCCCCCCCCCTTT...SSS..........K......",
    ".TCCCCCCCCCCTTT.gggg..................",
    ".TTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTT",
    "LLTTTTTTTTTTTTTTOOOOOOOOOOOOOOOOOOOOrr",
    "TTTTTTKKKTTTTTTTOOOOOOOOOOOOOKKKOOOOTT",
    "TTTTTKKKKKTTTTTTTTTTTTTTTTTTKKKKKTTTTT",
    "SSSTKKGGGKKTTTTTTTTTTTTTTTTKKGGGKKTTTT",
    ".gggKKGWGKKggggggggggggggggKKGWGKKgggg",
    "....KKGGGKK................KKGGGKK....",
    ".....KKKKK..................KKKKK.....",
    "......KKK....................KKK......",
};
static const char *const VEH_DUMP_TRUCK[] = {
    ".................TTTOTTTTTOTTTT.......",
    "..........GGGGGGGGGGGGGGGGGGGGGGGGG...",
    "............GGGGGGGGGGGGGGGGGGGGGGGGGG",
    "...OOOOOOOOOO.GGGGgGGGGgGGGGgGGGGgGGGG",
    "...OOOOOOOOOO.GGGGgGGGGgGGGGgGGGGgGGGG",
    "...OCWCCCCOOO.GGGGgGGGGgGGGGgGGGGgGGGG",
    "...CWCCCCCOOO.GGGGgGGGGgGGGGgGGGGgGGGG",
    "..CCCCCCCCOOO.GGGGgGGGGgGGGGgGGGGgGGGG",
    ".OCCCCCCCCOOO.GGGGgGGGGgGGGGgGGGGgGGGG",
    ".OOOOOOOOOOOO.GGGGgGGGGgGGGGgGGGGgGGGG",
    "LLOOOOOOOOOOO.GGGGgGGGGgGGGGgGGGGgGGGG",
    "OOOOOKKKOOOOO..gggggggggKKKgggggKKKgg.",
    "OOOOKKKKKOOOOOOOOOOOOOOKKKKKOOOKKKKKrr",
    "SSSKKGGGKKOOOOOOOOOOOOKKGGGKKOKKGGGKKO",
    ".ggKKGWGKKggggggggggggKKGWGKKgKKGWGKK.",
    "...KKGGGKK............KKGGGKK.KKGGGKK.",
    "....KKKKK..............KKKKK...KKKKK..",
    ".....KKK................KKK.....KKK...",
};
static const char *const VEH_TOW_FLATBED[] = {
    "......OOO.................................",
    "...TTTTTTTTTTT............................",
    "...TTTTTTTTTTT............................",
    "...TCWCCCCCTTT............................",
    "...CWCCCCCCTTT............................",
    "..CCCCCCCCCTTTg...........................",
    ".TCCCCCCCCCTTTg...........................",
    ".TTTTTTTTTTTTTgggg........................",
    "LLTTTTTTTTTTTTgSSSSSSSSSSSSSSSSSSSSSSSSSSS",
    "TTTTTTKKKTTTTTSSSSSSSSSSSSKKKSSSSSSKKKSSSS",
    "TTTTTKKKKKTTTTgggggggggggKKKKKggggKKKKKgrr",
    "SSSTKKGGGKKTTTggggggggggKKGGGKKggKKGGGKKgg",
    ".gggKKGWGKKgggggggggggggKKGWGKKggKKGWGKKgg",
    "....KKGGGKK.............KKGGGKK..KKGGGKK..",
    ".....KKKKK...............KKKKK....KKKKK...",
    "......KKK.................KKK......KKK....",
};
static const char *const VEH_FIRE_PUMPER[] = {
    ".....RRRBBB...............................",
    ".....RRRBBB...............................",
    "...RRRRRRRRRRRSSSSSSSSSSSSSSSSSSSSSSSSSSS.",
    "...RRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRR",
    "...RCWCCCCCRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRR",
    "...CWCCCCCCRRRRRSSSSSSSSSSSSSSSSSSSSSSSRRR",
    "..CCCCCCCCCRRRRRSggggggSggggggSgggggggSRRR",
    ".RCCCCCCCCCRRRRRSgGgGggSgGgGggSggGgGggSRRR",
    ".RRRRRRRRRRRRRRRSggggggSggggggSgggggggSRRR",
    "RRRRRRRRRRRRRRRRSggggggSggggggSgggggggSRrr",
    "LLRRRRRRRRRRRRRRSSSSSSSSSSSSSSSSSSSSSSSRRR",
    "RRRRRRKKKRRRRRRRRRRRRRRRKKKRRRRRRKKKRRRRRR",
    "RWWWWKKKKKWWWWWWWWWWWWWKKKKKWWWWKKKKKWWWWW",
    "SSSRKKGGGKKRRRRRRRRRRRKKGGGKKRRKKGGGKKRRRR",
    "...GKKGWGKKGGGGGGGGGGGKKGWGKKGGKKGWGKKGGG.",
    "....KKGGGKK...........KKGGGKK..KKGGGKK....",
    ".....KKKKK.............KKKKK....KKKKK.....",
    "......KKK...............KKK......KKK......",
};
static const char *const VEH_FIRE_LADDER[] = {
    ".SSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSS",
    "..S...S...S...S...S...S...S...S...S...S...S.",
    ".SSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSSS",
    "......RRRBBB........ggggg...................",
    "...RRRRRRRRRRR......ggggg...................",
    "...RRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRR",
    "...RCWCCCCCRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRR",
    "...CWCCCCCCRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRR",
    "..CCCCCCCCCRRRRRSSSSSSSSSSSSSSSSSSSSSSSSSRRR",
    ".RCCCCCCCCCRRRRRSgggggggSgggggggSgggggggSRRR",
    ".RRRRRRRRRRRRRRRSgggggggSgggggggSgggggggSRrr",
    "LLRRRRRRRRRRRRRRSSSSSSSSSSSSSSSSSSSSSSSSSRRR",
    "RRRRRRKKKRRRRRRRRRRRRRRRRRKKKRRRRRRKKKRRRRRR",
    "RWWWWKKKKKWWWWWWWWWWWWWWWKKKKKWWWWKKKKKWWWWW",
    "SSSRKKGGGKKRRRRRRRRRRRRRKKGGGKKRRKKGGGKKRRRR",
    "...GKKGWGKKGGGGGGGGGGGGGKKGWGKKGGKKGWGKKGGG.",
    "....KKGGGKK.............KKGGGKK..KKGGGKK....",
    ".....KKKKK...............KKKKK....KKKKK.....",
    "......KKK.................KKK......KKK......",
};
static const char *const VEH_ICE_CREAM_TRUCK[] = {
    ".......................WW...........",
    ".....................WWWW...........",
    ".....................RRRR...........",
    "............GWWWWWWWWWTTWWWWWWWWWWWW",
    "...WWWWWWWWWGWWWWWWWWWWWWWWWWWWWWWWW",
    "...WWWWWWWWWGWWWRRWWRRWWRRWWRRWWRRWW",
    "...WCWCCCCWWGWWWRWWWRWWWRWWWRWWWRWWW",
    "...CWCCCCCWWGWWWCCCCCCCCCCCCCCCCCCWW",
    "..CCCCCCCCWWGWWWCCOCCCRCCCNCCCCCCCWW",
    ".WCCCCCCCCWWGWWWCCTCCCTCCCTCCCCCCCWW",
    ".WWWWWWWWWWWGWWWCCCCCCCCCCCCCCCCCCWW",
    "LLWWWWWWWWWWGWWSSSSSSSSSSSSSSSSSSSSW",
    "WWWWWWKKKWWWGWWWWWWWWWWWWWWKKKWWWWrr",
    "BBBBBKKKKKBBBBBBBBBBBBBBBBKKKKKBBBBB",
    "BBBBKKGGGKKBBBBBBBBBBBBBBKKGGGKKBBBB",
    ".GGGKKGWGKKGGGGGGGGGGGGGGKKGWGKKGGG.",
    "....KKGGGKK..............KKGGGKK....",
    ".....KKKKK................KKKKK.....",
    "......KKK..................KKK......",
};
static const char *const VEH_SNOW_PLOUGH[] = {
    "......................TTTTTTTTTTTTTTTT......",
    "...................TTTTTTTTTTTTTTTTTTTTTTT..",
    "..........YYY....ggggggggggggggggggggggggggg",
    ".......OOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOO",
    ".......OOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOO",
    "S......OCWCCCCCOOOOOOOOOOOOOOOOOOOOOOOOOOOOO",
    "SW.....CWCCCCCCOOOOOYYKKYYKKYYKKYYKKYYKKYYOO",
    "SSG...CCCCCCCCCOOOOOYYKKYYKKYYKKYYKKYYKKYYOO",
    "SSG..OCCCCCCCCCOOOOOOOOOOOOOOOOOOOOOOOOOOOOO",
    "SSG..OOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOO",
    "SSG.LLOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOrr",
    "SSG.OOOOOOKKKOOOOOOOOOOOOOOOOOOOOOOKKKOOOOOO",
    "SSGggOOOOKKKKKOOOOOOOOOOOOOOOOOOOOKKKKKOOOOO",
    "SSGggSSOKKGGGKKOOOOOOOOOOOOOOOOOOKKGGGKKOOOO",
    "SSG..gggKKGWGKKggggggggggggggggggKKGWGKKggg.",
    "SSG.....KKGGGKK..................KKGGGKK....",
    "SSG......KKKKK....................KKKKK.....",
    "SSG.......KKK......................KKK......",
};
static const char *const VEH_PARADE_FLOAT[] = {
    ".....................KK.....................",
    "......RR..YY.........KKK...........BB..RR...",
    ".....RRRRYYYY......KKKKK..........BBBBRRRR..",
    ".....RRRRYYYY.......TTT...........BBBBRRRR..",
    "......RR..YY........RRRR...........BB..RR...",
    "......S...S.......TRRRRT...........S...S....",
    "......S...S.HHHHHHHHHHHHHHHHHHHH...S...S....",
    "......S...S.AAAAAAAAAAAAAAAAAAAA...S...S....",
    "...AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA...",
    "...AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA...",
    "..HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH..",
    ".RRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRR.",
    ".RRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRRR.",
    ".WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW.",
    ".WWWWWWKKKKKWWWWWWWWWWWWWWWWWWWWKKKKKWWWWWW.",
    ".BBBBBKKKKKKKBBBBBBBBBBBBBBBBBBKKKKKKKBBBBB.",
    ".BBBBBKKGWGKKBBBBBBBBBBBBBBBBBBKKGWGKKBBBBB.",
    ".ggaagKKKKKKKggaaggaaggaaggaaggKKKKKKKgaagg.",
    ".......KKKKK....................KKKKK.......",
};

static const Vehicle VEHICLES[] = {
    {VEH_SEDAN, 34, 13, 240, VW_ANY,    0x0FF, true },  // Sedan
    {VEH_PICKUP, 36, 15, 200, VW_ANY,    0x0FF, true },  // Pickup
    {VEH_HATCHBACK, 28, 13, 180, VW_ANY,    0x0FF, true },  // Hatchback
    {VEH_WAGON, 34, 13, 160, VW_ANY,    0x0FF, true },  // Wagon
    {VEH_PANEL_VAN, 34, 17, 140, VW_DAY,    0x036, true },  // Panel van
    {VEH_LOADED_PICKUP, 36, 15, 100, VW_DAY,    0x01B, true },  // Loaded pickup
    {VEH_MAIL_TRUCK, 30, 17, 100, VW_DAY,    0x000, true },  // Mail truck
    {VEH_SCHOOL_BUS, 44, 18,  90, VW_DAY,    0x000, false},  // School bus
    {VEH_BOX_TRUCK, 40, 19,  80, VW_DAY,    0x094, true },  // Box truck
    {VEH_POLICE_CRUISER, 34, 15,  70, VW_ANY,    0x000, true },  // Police cruiser
    {VEH_TRACTOR, 30, 18,  60, VW_DAY,    0x009, true },  // Tractor
    {VEH_SHERIFF_SUV, 34, 17,  40, VW_ANY,    0x000, true },  // Sheriff SUV
    {VEH_SHORT_BUS, 32, 18,  36, VW_DAY,    0x000, false},  // Short bus
    {VEH_CAMPER, 40, 18,  30, VW_DAY,    0x214, true },  // Camper
    {VEH_AMBULANCE, 37, 19,  24, VW_ANY,    0x000, false},  // Ambulance
    {VEH_TOW_TRUCK_BOOM, 38, 18,  20, VW_ANY,    0x000, false},  // Tow truck (boom)
    {VEH_DUMP_TRUCK, 38, 18,  18, VW_DAY,    0x000, false},  // Dump truck
    {VEH_TOW_FLATBED, 42, 16,  16, VW_ANY,    0x000, true },  // Tow (flatbed)
    {VEH_FIRE_PUMPER, 42, 18,  14, VW_ANY,    0x000, false},  // Fire pumper
    {VEH_FIRE_LADDER, 44, 19,  10, VW_ANY,    0x000, false},  // Fire ladder
    {VEH_ICE_CREAM_TRUCK, 36, 19,  12, VW_DAY,    0x000, false},  // Ice cream truck
    {VEH_SNOW_PLOUGH, 44, 18, 120, VW_WINTER, 0x000, false},  // Snow plough
    {VEH_PARADE_FLOAT, 44, 19, 200, VW_HOLIDAY, 0x00B, false},  // Parade float
};
#define VEHICLE_COUNT ((int)(sizeof(VEHICLES) / sizeof(VEHICLES[0])))

// ==== END VEHICLE TABLES ====

static RGB vehicle_colour(char ch, const RGB *way) {
    switch (ch) {
        case 'K': return (RGB){0, 0, 0};
        case 'g': return (RGB){85, 85, 85};
        case 'G': return (RGB){170, 170, 170};
        case 'W': return (RGB){255, 255, 255};
        case 'S': return (RGB){170, 170, 170};
        case 'C': return (RGB){85, 170, 255};
        case 'R': return (RGB){255, 0, 0};
        case 'r': return (RGB){170, 0, 0};
        case 'O': return (RGB){255, 170, 0};
        case 'Y': return (RGB){255, 255, 0};
        case 'B': return (RGB){0, 85, 170};
        case 'b': return (RGB){0, 0, 170};
        case 'N': return (RGB){0, 170, 0};
        case 'n': return (RGB){0, 85, 0};
        case 'T': return (RGB){170, 85, 0};
        case 'L': return (RGB){255, 255, 170};
        case 'H': return way ? lighten(way[0]) : (RGB){255, 255, 255};
        case 'A': return way ? way[0] : (RGB){255, 255, 255};
        case 'a': return way ? way[1] : (RGB){85, 85, 85};
        default:  return (RGB){0, 0, 0};
    }
}

// x0,y0 is the BOTTOM-left: vehicles sit on a road, so the baseline is the
// useful anchor rather than the top.
static void draw_vehicle(GContext *ctx, const Vehicle *v, int x0, int y0,
                         int way_idx) {
    const RGB *way = (way_idx >= 0) ? VEH_WAYS[way_idx] : NULL;
    for (int j = 0; j < v->h; j++) {
        const char *row = v->rows[j];
        // Drawn in runs of one colour: a truck is ~700 pixels but only ~150
        // runs, and every run is one fill.
        for (int i = 0; i < v->w; ) {
            char ch = row[i];
            int start = i;
            while (i < v->w && row[i] == ch) i++;
            if (ch == '.') continue;
            hline(ctx, x0 + start, x0 + i - 1, y0 - v->h + 1 + j,
                  vehicle_colour(ch, way));
        }
    }
}

// A moving car after dark has its headlights on: a dithered cone thrown ahead
// from the lamp ('L') on its nose. Parked cars are switched off.
static void draw_headlight_beam(GContext *ctx, const Vehicle *v, int x0, int y0) {
    for (int j = 0; j < v->h; j++) {
        const char *lamp = strchr(v->rows[j], 'L');
        if (!lamp) continue;
        int lx = x0 + (int)(lamp - v->rows[j]);
        int ly = y0 - v->h + 1 + j;
        for (int k = 1; k <= 14; k++) {
            for (int dy = -(k / 6); dy <= k / 3; dy++) {
                if (ly + dy <= y0 && dither(lx - k, ly + dy, k < 7 ? 2 : 1)) {
                    px(ctx, lx - k, ly + dy, (RGB){255, 255, 85});
                }
            }
        }
        return;
    }
}

// Pick the n-th set bit of a colourway mask, or -1 for fixed art.
static int pick_way(uint16_t mask, uint32_t h) {
    if (!mask) return -1;
    int n = 0;
    for (int i = 0; i < VEH_WAY_COUNT; i++) if (mask & (1u << i)) n++;
    int want = (int)(h % (uint32_t)n);
    for (int i = 0; i < VEH_WAY_COUNT; i++) {
        if (!(mask & (1u << i))) continue;
        if (want-- == 0) return i;
    }
    return -1;
}

static uint32_t veh_hash(uint32_t v) {
    v ^= v >> 13; v *= 2246822519u; v ^= v >> 16; v *= 2654435761u; v ^= v >> 15;
    return v;
}

static bool vehicle_eligible(const Vehicle *v, bool daylight, bool want_park) {
    if (want_park && !v->park) return false;
    if (v->when == VW_WINTER)  return s_season == SEA_WINTER;
    if (v->when == VW_HOLIDAY) return daylight && s_holiday != HOL_NONE;
    if (v->when == VW_DAY)     return daylight;
    return true;
}

// Weighted pick over whatever is eligible right now.
static const Vehicle *pick_vehicle(uint32_t h, bool daylight, bool want_park) {
    uint32_t total = 0;
    for (int i = 0; i < VEHICLE_COUNT; i++) {
        if (vehicle_eligible(&VEHICLES[i], daylight, want_park)) {
            total += VEHICLES[i].weight;
        }
    }
    if (!total) return NULL;
    uint32_t pick = h % total;
    for (int i = 0; i < VEHICLE_COUNT; i++) {
        const Vehicle *v = &VEHICLES[i];
        if (!vehicle_eligible(v, daylight, want_park)) continue;
        if (pick < v->weight) return v;
        pick -= v->weight;
    }
    return NULL;
}

// --- parked cars -----------------------------------------------------------
//
// The kerb used to hold the same red, blue and white car for ever. Each slot
// now picks its own vehicle and colour from a hash of the DAY, the HOUR and
// the slot index, so the street turns over about once an hour — often enough
// to notice across a day, never often enough to flicker while you are looking
// at it. Re-drawing the same minute always gives the same cars, which is what
// stops a redraw from teleporting them.

#if HAS_CARS
static void draw_parked(GContext *ctx, int cur_min, bool daylight,
                        int busy_x0, int busy_x1) {
    time_t now = time(NULL);
    struct tm *t = localtime(&now);
    uint32_t day = t ? (uint32_t)t->tm_yday : 0;
    for (int i = 0; i < CAR_COUNT; i++) {
        uint32_t h = veh_hash(day * 1000u + (uint32_t)(cur_min / 60) * 10u + i);
        const Vehicle *v = pick_vehicle(h, daylight, true);
        if (!v) continue;
        int x = CAR_X[i] - v->w / 2;
        if (busy_x0 <= x + v->w && busy_x1 >= x - 1) continue;
        draw_vehicle(ctx, v, x, STREET_Y - 1, pick_way(v->ways_mask, h >> 9));
    }
}
#endif

// --- traffic ---------------------------------------------------------------
//
// A crossing occupies one window and the sprite steps across on the existing
// minute tick — no extra timer, so no extra battery. Same shape as the Pixel
// City fly-bys, including the two bugs they already fixed: the sweep runs from
// one-pixel-showing to one-pixel-showing rather than across the full span (or
// the first and last minute of every crossing show nothing), and daylight is
// frozen at the window's start so a crossing straddling sunrise cannot swap to
// a different pool halfway over.

#define TRAFFIC_SLOT_MIN 5
#define TRAFFIC_PCT      22      // two or three crossings an hour

static int traffic_slot_hash(int cur_min, uint32_t *out) {
    time_t now = time(NULL);
    struct tm *t = localtime(&now);
    uint32_t slot = (t ? (uint32_t)t->tm_yday : 0) * 300u
                  + (uint32_t)(cur_min / TRAFFIC_SLOT_MIN);
    *out = veh_hash(slot ^ 0x5EED1234u);
    return 0;
}

// Reports the span a passing vehicle covers so that any parked car there can be
// left out — they compete for the same strip of kerb and cannot both have it. A
// span rather than a slot number, because a bus is long enough to cover two.
// With nothing passing the span is off-screen and matches no slot.
static void draw_traffic(GContext *ctx, GRect bounds, int cur_min,
                         int sunrise, int sunset, int *busy_x0, int *busy_x1) {
    *busy_x0 = *busy_x1 = -1000;
#if !HAS_CARS
    // Gabbro has no room for a vehicle at all — its kerb starts at y=232 and
    // the sunrise/sunset row already occupies y=216..236, so a sprite on
    // the road would be mostly behind the chrome. That is exactly why
    // it has no parked cars either; passing traffic is no different.
    (void)ctx; (void)bounds; (void)cur_min; (void)sunrise; (void)sunset;
#else
    uint32_t h;
    traffic_slot_hash(cur_min, &h);
    if ((h % 100u) >= TRAFFIC_PCT) return;

    int win_start = (cur_min / TRAFFIC_SLOT_MIN) * TRAFFIC_SLOT_MIN;
    bool daylight = minute_in_window(win_start, sunrise, sunset);

    const Vehicle *v = pick_vehicle(h >> 7, daylight, false);
    if (!v) return;

    int step = cur_min % TRAFFIC_SLOT_MIN;
    int first = bounds.size.w - 1;
    int last = 1 - (int)v->w;
    int x = first - ((first - last) * step) / (TRAFFIC_SLOT_MIN - 1);
    if (!daylight) draw_headlight_beam(ctx, v, x, STREET_Y - 1);
    draw_vehicle(ctx, v, x, STREET_Y - 1, pick_way(v->ways_mask, h >> 17));
    *busy_x0 = x;
    *busy_x1 = x + (int)v->w - 1;
#endif
}

// ============================================================================
// DRAWING: HOLIDAY DRESSING
// ============================================================================
//
// Everything here is layered over the finished storefront row — no shop moves
// and no facade is repainted. Positions are derived from the existing
// per-platform tables (SHOPS spans, GROUND_Y, the band offsets), so the
// dressing follows all three screen sizes without a fourth table.
//
// Where decoration may go, and the one rule that matters:
//
//     sky            fireworks, bats, a banner strung across the street
//     cornice band   string lights, swag bunting
//     SIGN BOARDS    nothing, ever
//     display glass  wreaths, hearts, trees, cobwebs
//     sidewalk       pumpkins, cornstalks, presents, a tree
//
// The mock-up pass put the per-shop motifs one band too high and every shop
// name came back with a wreath through it. The names are the only thing on
// this face that has to be READ; decoration goes above the board or below it.

// Mid display glass, and a wreath that fits inside it — both derived so they
// land correctly on 144x168, 200x228 and the round 260x260.
#define MOTIF_Y   (GROUND_Y - (DISP_TOP + BULK_H) / 2)
#define MOTIF_R   ((DISP_TOP - BULK_H) / 4)
#define BANNER_Y  (ROOF_HIGHEST + 4)
#define PENNANT_Y (ROOF_HIGHEST - 8)

static const RGB HOL_RED   = {255,   0,   0};
static const RGB HOL_WHITE = {255, 255, 255};
static const RGB HOL_BLUE  = {  0,   0, 170};
static const RGB HOL_GREEN = {  0, 170,   0};
static const RGB HOL_DGREEN = { 0,  85,   0};
static const RGB HOL_ORANGE = {255, 170,   0};
static const RGB HOL_GOLD  = {255, 255,  85};

// Cornice strings and window candles follow the shop windows, not the sun:
// a snowy December afternoon with the storefronts glowing and the garland
// above them dark reads as a fault, not as daylight.
static bool holiday_lit(SkyPhase phase) { return lights_wanted(phase); }

// --- primitives -------------------------------------------------------------

// Bunting swagged in shallow arcs. An arc, not a straight band: a flat stripe
// of colour under a cornice reads as paint, and the point of bunting is that
// it hangs.
//
// `next` carries the colour cycle on from one shop to the next. A shop only has
// room for two or three swags, so restarting the cycle at every shopfront meant
// the blue of red-white-and-blue, and most of a rainbow, never appeared.
static void draw_swag(GContext *ctx, int x0, int x1, int y,
                      const RGB *cols, int ncol, int *next, int depth) {
    int span = x1 - x0;
    if (span < 8) return;
    int n = span / 14;
    if (n < 1) n = 1;
    int seg = span / n;
    if (seg < 4) return;
    for (int i = 0; i < n; i++) {
        RGB c = cols[(*next)++ % ncol];
        int sx = x0 + seg * i;
        for (int k = 0; k <= seg; k++) {
            // sin over the segment, from the fixed-point table
            int32_t a = DEG_TO_TRIGANGLE((k * 180) / seg);
            int dy = (int)(((int64_t)sin_lookup(a) * depth) / TRIG_MAX_RATIO);
            vline(ctx, sx + k, y, y + dy, c);
            px(ctx, sx + k, y + dy, darken(c));
        }
        vline(ctx, sx, y, y + 2, darken(c));
    }
}

// Triangular pennants on a catenary, run right across the street.
static void draw_pennants(GContext *ctx, int y, const RGB *cols, int ncol,
                          SkyPhase phase, int sag) {
    RGB line = (phase == PHASE_DAY) ? (RGB){85, 85, 85} : BLACK;
    int x0 = 2, x1 = SCREEN_W - 3, span = x1 - x0;
    for (int x = x0; x <= x1; x++) {
        int32_t a = DEG_TO_TRIGANGLE(((x - x0) * 180) / span);
        px(ctx, x, y + (int)(((int64_t)sin_lookup(a) * sag) / TRIG_MAX_RATIO), line);
    }
    int i = 0;
    for (int sx = x0 + 4; sx < x1 - 6; sx += 12, i++) {
        int32_t a = DEG_TO_TRIGANGLE(((sx - x0) * 180) / span);
        int top = y + (int)(((int64_t)sin_lookup(a) * sag) / TRIG_MAX_RATIO);
        RGB c = cols[i % ncol];
        for (int k = 0; k < 7; k++) {
            int hw = (7 - k) / 2;
            hline(ctx, sx + 3 - hw, sx + 3 + hw, top + 1 + k, c);
        }
    }
}

// A wire of bulbs. Dark by day; at night each bulb gets a halo, which is the
// entire reason to hang them.
static void draw_string_lights(GContext *ctx, int x0, int x1, int y,
                               SkyPhase phase, int sag, const RGB *cols, int ncol) {
    int span = x1 - x0;
    if (span < 8) return;
    RGB wire = (phase == PHASE_DAY) ? (RGB){85, 85, 85} : BLACK;
    for (int x = x0; x <= x1; x++) {
        int32_t a = DEG_TO_TRIGANGLE(((x - x0) * 180) / span);
        px(ctx, x, y + (int)(((int64_t)sin_lookup(a) * sag) / TRIG_MAX_RATIO), wire);
    }
    bool lit = holiday_lit(phase);
    int i = 0;
    for (int sx = x0 + 3; sx < x1 - 2; sx += 7, i++) {
        int32_t a = DEG_TO_TRIGANGLE(((sx - x0) * 180) / span);
        int by = y + (int)(((int64_t)sin_lookup(a) * sag) / TRIG_MAX_RATIO) + 1;
        RGB c = cols[i % ncol];
        if (!lit) c = darken(c);
        px(ctx, sx, by, c);
        px(ctx, sx, by + 1, c);
        if (lit) {
            static const int8_t hal[4][2] = {{-1, 0}, {1, 0}, {0, -1}, {0, 2}};
            for (int k = 0; k < 4; k++) {
                if (dither(sx + hal[k][0], by + hal[k][1], 2)) {
                    px(ctx, sx + hal[k][0], by + hal[k][1], c);
                }
            }
        }
    }
}

static void draw_wreath(GContext *ctx, int cx, int cy, int r, RGB bow) {
    for (int a = 0; a < 360; a += 12) {
        int32_t rad = DEG_TO_TRIGANGLE(a);
        int x = cx + (int)(((int64_t)cos_lookup(rad) * r) / TRIG_MAX_RATIO);
        int y = cy + (int)(((int64_t)sin_lookup(rad) * r) / TRIG_MAX_RATIO);
        disc(ctx, x, y, 1, (a % 24) ? HOL_DGREEN : HOL_GREEN);
    }
    px(ctx, cx - 1, cy + r, bow);
    px(ctx, cx + 1, cy + r, bow);
    px(ctx, cx, cy + r + 1, bow);
}

static void draw_heart(GContext *ctx, int cx, int cy, int r, RGB c) {
    int hr = (r * 3) / 5;
    if (hr < 1) hr = 1;
    disc(ctx, cx - hr, cy - hr, hr, c);
    disc(ctx, cx + hr, cy - hr, hr, c);
    for (int k = 0; k <= r + hr; k++) {
        int half = r + hr - k;
        hline(ctx, cx - half, cx + half, cy - hr + k, c);
    }
}

// Evergreen rope spiralled up a lamppost.
static void draw_garland_post(GContext *ctx, int x, int ground_y, int h) {
    for (int k = 0; k < h - 8; k++) {
        int32_t a = DEG_TO_TRIGANGLE((k * 32) % 360);
        int dx = (int)(((int64_t)sin_lookup(a) * 2) / TRIG_MAX_RATIO);
        px(ctx, x + dx, ground_y - 2 - k, (k % 3) ? HOL_GREEN : HOL_DGREEN);
        px(ctx, x + dx + 1, ground_y - 2 - k, HOL_DGREEN);
    }
    int top = ground_y - h + 6;
    hline(ctx, x - 2, x + 2, top, HOL_RED);
}

static void draw_pumpkin(GContext *ctx, int x, int base_y, int r,
                         bool carved, SkyPhase phase) {
    for (int dy = -r; dy <= r; dy++) {
        int hw = (disc_hw(r, dy) * 6) / 5;
        hline(ctx, x - hw, x + hw, base_y - r + dy, HOL_ORANGE);
    }
    vline(ctx, x - 2, base_y - 2 * r + 1, base_y - 1, darken(HOL_ORANGE));
    vline(ctx, x + 2, base_y - 2 * r + 1, base_y - 1, darken(HOL_ORANGE));
    vline(ctx, x, base_y - 2 * r - 1, base_y - 2 * r, HOL_DGREEN);
    if (carved) {
        RGB face = holiday_lit(phase) ? LIT_WIN : (RGB){85, 0, 0};
        px(ctx, x - 2, base_y - r - 1, face);
        px(ctx, x + 2, base_y - r - 1, face);
        hline(ctx, x - 2, x + 2, base_y - r + 2, face);
    }
}

// A shock of dried corn: stalks splayed above and below the twine that binds
// them, with leaves breaking off to either side.
static void draw_cornstalk(GContext *ctx, int x, int base_y, int h) {
    static const RGB straw[3] = {{255, 255, 85}, {255, 170, 0}, {170, 170, 0}};
    int tie = h / 2;
    for (int k = 0; k <= h; k++) {
        int from = (k > tie) ? k - tie : tie - k;
        for (int i = -2; i <= 2; i++) {
            px(ctx, x + i + (i * from) / (h / 2 + 2), base_y - k, straw[(i + 2) % 3]);
        }
        if (k > tie && (k % 4) == 0) {
            int s = (k % 8) ? 1 : -1;
            int hw = 2 + (2 * from) / (h / 2 + 2);
            px(ctx, x + s * (hw + 1), base_y - k, straw[2]);
            px(ctx, x + s * (hw + 2), base_y - k + 1, straw[2]);
        }
    }
    hline(ctx, x - 2, x + 2, base_y - tie, (RGB){170, 0, 0});
    hline(ctx, x - 2, x + 2, base_y - tie + 1, (RGB){170, 0, 0});
}

static void draw_cobweb(GContext *ctx, int x, int y, int size) {
    RGB c = {170, 170, 170};
    for (int k = 0; k < size; k++) {
        px(ctx, x + k, y, c);
        px(ctx, x, y + k, c);
        px(ctx, x + k, y + k, c);
    }
    for (int r = 3; r <= 6; r += 3) {
        for (int k = 0; k <= r; k++) px(ctx, x + k, y + (r - k), c);
    }
}

// Black on a night sky is nearly nothing, so the wings carry a dark violet
// edge and the eyes are lit. They beat once a minute, with the redraw.
static void draw_bat(GContext *ctx, int x, int y, bool wings_up) {
    static const char *const UP[]   = {"v.........v", "Kv..K.K..vK", "KKvvKKKvvKK",
                                       ".KKKYKYKKK.", "...KKKKK...", ".....K....."};
    static const char *const DOWN[] = {"....K.K....", "..vvKKKvv..", ".vKKYKYKKv.",
                                       "vKKKKKKKKKv", "K.K..K..K.K", "K.........K"};
    const char *const *rows = wings_up ? UP : DOWN;
    for (int j = 0; j < 6; j++) {
        for (int i = 0; i < 11; i++) {
            char ch = rows[j][i];
            if (ch == '.') continue;
            px(ctx, x - 5 + i, y + j, ch == 'Y' ? HOL_GOLD
                                    : ch == 'v' ? (RGB){170, 85, 170} : BLACK);
        }
    }
}

static void draw_us_flag(GContext *ctx, int x, int y) {
    vline(ctx, x, y, y + 10, (RGB){85, 85, 0});
    fill_rect(ctx, x + 1, y, x + 10, y + 2, HOL_RED);
    fill_rect(ctx, x + 1, y + 3, x + 10, y + 4, HOL_WHITE);
    fill_rect(ctx, x + 1, y + 5, x + 10, y + 6, HOL_RED);
    fill_rect(ctx, x + 1, y, x + 5, y + 3, HOL_BLUE);
    px(ctx, x + 2, y + 1, HOL_WHITE);
    px(ctx, x + 4, y + 1, HOL_WHITE);
    px(ctx, x + 3, y + 2, HOL_WHITE);
}

// Six-stripe rainbow flag on a pole, the same footprint as draw_us_flag.
static void draw_pride_flag(GContext *ctx, int x, int y) {
    static const RGB STRIPES[6] = {{255,0,0}, {255,170,0}, {255,255,0},
                                   {0,170,0}, {0,85,255}, {170,0,170}};
    vline(ctx, x, y, y + 10, (RGB){85, 85, 0});
    for (int k = 0; k < 6; k++) hline(ctx, x + 1, x + 10, y + k, STRIPES[k]);
}

static void draw_firework(GContext *ctx, int cx, int cy, int r, RGB c) {
    for (int a = 0; a < 360; a += 30) {
        int32_t rad = DEG_TO_TRIGANGLE(a);
        for (int t = r - 3; t <= r; t++) {
            int x = cx + (int)(((int64_t)cos_lookup(rad) * t) / TRIG_MAX_RATIO);
            int y = cy + (int)(((int64_t)sin_lookup(rad) * t) / TRIG_MAX_RATIO);
            px(ctx, x, y, (t < r) ? c : lighten(c));
        }
    }
    disc(ctx, cx, cy, 1, HOL_WHITE);
}

// A cloth banner strung over the street between two buildings. The most
// small-town device there is, and the only decoration that carries words.
static void draw_banner(GContext *ctx, int y, const char *text, RGB bg, RGB fg,
                        SkyPhase phase) {
    int w = text_width(text) + 14;
    if (w > SCREEN_W - 8) return;              // no room on this platform
    int x0 = (SCREEN_W - w) / 2, x1 = x0 + w;
    RGB rope = (phase == PHASE_DAY) ? (RGB){85, 85, 85} : BLACK;
    hline(ctx, 0, x0, y - 2, rope);
    hline(ctx, x1, SCREEN_W - 1, y - 2, rope);
    fill_rect(ctx, x0, y - 2, x1, y + 10, bg);
    frame_rect(ctx, x0, y - 2, x1, y + 10, darken(bg));
    for (int x = x0; x <= x1; x += 6) {        // scalloped hem
        hline(ctx, x, x + 2, y + 11, darken(bg));
    }
    draw_text_centered(ctx, text, SCREEN_W / 2, y + 2, fg, darken(bg));
}

static void draw_xmas_tree(GContext *ctx, int x, int base_y, int h, SkyPhase phase) {
    int tiers = 4;
    for (int t = 0; t < tiers; t++) {
        int ty = base_y - 3 - (h - 6) * t / tiers;
        int hw = h / 3 - t * (h / 12);
        int rows = (h - 6) / tiers + 2;
        for (int k = 0; k < rows; k++) {
            int half = hw - k * hw / rows;
            if (half < 0) half = 0;
            hline(ctx, x - half, x + half, ty - k, (k % 2) ? HOL_GREEN : HOL_DGREEN);
        }
    }
    fill_rect(ctx, x - 1, base_y - 3, x + 1, base_y, (RGB){85, 85, 0});
    static const RGB baub[4] = {{255,0,0}, {255,255,85}, {85,170,255}, {255,255,255}};
    bool lit = holiday_lit(phase);
    int i = 0;
    for (int k = 4; k < h - 4; k += 3, i++) {
        RGB c = baub[i % 4];
        if (!lit) c = darken(c);
        px(ctx, x + ((i % 2) ? 3 : -3), base_y - k, c);
    }
    RGB star = lit ? HOL_GOLD : (RGB){255, 255, 0};
    px(ctx, x, base_y - h, star);
    hline(ctx, x - 1, x + 1, base_y - h + 1, star);
}

static void draw_present(GContext *ctx, int x, int base_y, RGB c) {
    fill_rect(ctx, x, base_y - 6, x + 7, base_y, c);
    vline(ctx, x + 3, base_y - 6, base_y, HOL_GOLD);
    hline(ctx, x, x + 7, base_y - 4, HOL_GOLD);
}

// --- the dressings, in three passes -----------------------------------------
//
// Split by depth: what sits behind the town, what hangs on the facades, and
// what is strung across in front of everything.

static void draw_holiday_sky(GContext *ctx, SkyPhase phase) {
    if (s_holiday == HOL_HALLOWEEN && phase != PHASE_DAY) {
        // Below the clock, above the pennants, drifting a little each minute.
        int by = CLOCK_RECT_Y + CLOCK_RECT_H;
        draw_bat(ctx, SCREEN_W / 5 + (s_frame * 3) % 11, by + 4, s_frame & 1);
        draw_bat(ctx, (SCREEN_W * 4) / 5 - (s_frame * 5) % 13, by + 2, !(s_frame & 1));
        draw_bat(ctx, SCREEN_W / 2 + (s_frame * 7) % 9, by + 1, s_frame & 1);
    }
    if (s_fireworks) {
        int top = CLOCK_RECT_Y + CLOCK_RECT_H + 4;
        int band = ROOF_HIGHEST - top;
        if (band < 12) band = 12;
        // A different volley every minute. Fixed bursts read as wallpaper.
        static const RGB SHELL[5] = {{255,255,85}, {255,85,85}, {85,170,255},
                                     {85,255,85}, {255,85,255}};
        static const uint8_t AT[3] = {20, 80, 50};       // % across
        for (int i = 0; i < 3; i++) {
            int h = hash3(s_frame, i, 11);
            draw_firework(ctx, (SCREEN_W * AT[i]) / 100 + (h % 25) - 12,
                          top + 4 + (h / 25) % (band - 8), 7 + (h % 5),
                          SHELL[(s_frame + i * 2) % 5]);
        }
    }
}

static void draw_holiday_facades(GContext *ctx, SkyPhase phase) {
    static const RGB PATRIOT[3] = {{255,0,0}, {255,255,255}, {0,0,170}};
    static const RGB HALLOW[2]  = {{255,170,0}, {85,0,85}};
    static const RGB AUTUMN[2]  = {{170,85,0}, {255,170,0}};
    static const RGB LOVE[2]    = {{255,85,85}, {255,255,255}};
    static const RGB XMAS[4]    = {{255,0,0}, {0,170,0}, {255,255,85}, {85,170,255}};
    static const RGB NYE[2]     = {{255,255,85}, {255,255,255}};
    static const RGB RAINBOW[6] = {{255,0,0}, {255,170,0}, {255,255,0},
                                   {0,170,0}, {0,85,255}, {170,0,170}};

    int swag = 0;
    for (int i = 0; i < SHOP_COUNT; i++) {
        const Shop *sh = &SHOPS[i];
        int x0 = sh->x0 + 2, x1 = sh->x1 - 2;
        int cx = (sh->x0 + sh->x1) / 2;
        int sy = sh->roof + 6;

        switch (s_holiday) {
            case HOL_VALENTINES:
                draw_swag(ctx, x0, x1, sy, LOVE, 2, &swag, 4);
                draw_heart(ctx, cx, MOTIF_Y, MOTIF_R, HOL_RED);
                break;
            case HOL_MEMORIAL:
            case HOL_LABOR:
            case HOL_JULY4:
                draw_swag(ctx, x0, x1, sy, PATRIOT, 3, &swag, 5);
                draw_us_flag(ctx, cx - 5, MOTIF_Y - 4);
                break;
            case HOL_PRIDE:
                draw_swag(ctx, x0, x1, sy, RAINBOW, 6, &swag, 4);
                draw_pride_flag(ctx, cx - 5, MOTIF_Y - 4);
                break;
            case HOL_HALLOWEEN:
                draw_swag(ctx, x0, x1, sy, HALLOW, 2, &swag, 4);
                if (i < 4) draw_cobweb(ctx, sh->x0 + 5, GROUND_Y - DISP_TOP + 1, 7);
                break;
            case HOL_THANKSGIVING:
                draw_swag(ctx, x0, x1, sy, AUTUMN, 2, &swag, 3);
                draw_wreath(ctx, cx, MOTIF_Y, MOTIF_R, (RGB){170, 85, 0});
                break;
            case HOL_CHRISTMAS:
                draw_string_lights(ctx, x0, x1, sy, phase, 3, XMAS, 4);
                draw_wreath(ctx, cx, MOTIF_Y, MOTIF_R, HOL_RED);
                break;
            case HOL_NEW_YEAR:
                draw_string_lights(ctx, x0, x1, sy, phase, 3, NYE, 2);
                draw_wreath(ctx, cx, MOTIF_Y, MOTIF_R, HOL_RED);
                break;
            default:
                break;
        }
    }
}

static void draw_holiday_street(GContext *ctx, SkyPhase phase) {
    switch (s_holiday) {
        case HOL_HALLOWEEN:
            for (int i = 0; i < SHOP_COUNT; i++) {
                draw_pumpkin(ctx, SHOPS[i].x0 + 8, GROUND_Y - 1,
                             MOTIF_R - 1, (i % 2) == 0, phase);
            }
            break;
        case HOL_THANKSGIVING:
            for (int i = 0; i < LAMP_COUNT; i++) {
                draw_cornstalk(ctx, LAMPS[i].x + 6, GROUND_Y - 1, GROUND_Y / 8);
            }
            for (int i = 0; i < SHOP_COUNT; i++) {
                draw_pumpkin(ctx, SHOPS[i].x0 + 8, GROUND_Y - 1, MOTIF_R - 2,
                             false, phase);
            }
            break;
        case HOL_CHRISTMAS:
        case HOL_NEW_YEAR: {
            for (int i = 0; i < LAMP_COUNT; i++) {
                draw_garland_post(ctx, LAMPS[i].x, GROUND_Y - 1, LAMPS[i].h);
            }
            const Shop *mid = &SHOPS[SHOP_COUNT / 2];
            int tx = (mid->x0 + mid->x1) / 2;
            int th = (GROUND_Y - ROOF_HIGHEST) / 3;
            draw_xmas_tree(ctx, tx, GROUND_Y - 1, th, phase);
            draw_present(ctx, tx - 12, GROUND_Y - 1, HOL_RED);
            draw_present(ctx, tx + 6, GROUND_Y - 1, HOL_BLUE);
            break;
        }
        default:
            break;
    }
}

static void draw_holiday_front(GContext *ctx, SkyPhase phase) {
    static const RGB HALLOW[3] = {{255,170,0}, {85,0,85}, {0,0,0}};
    static const RGB PATRIOT[4] = {{255,0,0}, {255,255,255}, {0,0,170}, {255,255,85}};
    static const RGB RAINBOW[6] = {{255,0,0}, {255,170,0}, {255,255,0},
                                   {0,170,0}, {0,85,255}, {170,0,170}};

    switch (s_holiday) {
        case HOL_VALENTINES:
            draw_banner(ctx, BANNER_Y, "BE MINE", (RGB){255, 85, 85},
                        HOL_WHITE, phase);
            break;
        case HOL_MEMORIAL:
            draw_pennants(ctx, PENNANT_Y, PATRIOT, 4, phase, 4);
            draw_banner(ctx, BANNER_Y, "MEMORIAL DAY", (RGB){0, 0, 85},
                        HOL_WHITE, phase);
            break;
        case HOL_LABOR:
            draw_pennants(ctx, PENNANT_Y, PATRIOT, 4, phase, 4);
            draw_banner(ctx, BANNER_Y, "LABOR DAY", (RGB){0, 0, 85},
                        HOL_WHITE, phase);
            break;
        case HOL_JULY4:
            draw_pennants(ctx, PENNANT_Y, PATRIOT, 4, phase, 4);
            draw_banner(ctx, BANNER_Y, "JULY 4TH", (RGB){170, 0, 0},
                        (RGB){255, 255, 170}, phase);
            break;
        case HOL_PRIDE:
            draw_pennants(ctx, PENNANT_Y, RAINBOW, 6, phase, 4);
            draw_banner(ctx, BANNER_Y, "PRIDE", (RGB){170, 0, 170},
                        HOL_WHITE, phase);
            break;
        case HOL_HALLOWEEN:
            draw_pennants(ctx, PENNANT_Y, HALLOW, 3, phase, 6);
            break;
        case HOL_THANKSGIVING:
            draw_banner(ctx, BANNER_Y, "GIVE THANKS", (RGB){170, 85, 0},
                        (RGB){255, 255, 170}, phase);
            break;
        case HOL_NEW_YEAR:
            draw_banner(ctx, BANNER_Y, "HAPPY NEW YEAR", (RGB){0, 0, 85},
                        HOL_GOLD, phase);
            break;
        default:
            break;
    }
}

// ============================================================================
// DRAWING: WEATHER PARTICLES
// ============================================================================


static void draw_clouds(GContext *ctx, GRect bounds, int frame, int cover) {
    if (cover < 10) return;

    int w = bounds.size.w;
    int n = (cover * 7) / 100;
    if (n < 1) n = 1;
    int base_r = 4 + (cover * 8) / 100;

    graphics_context_set_fill_color(ctx, GColorFromRGB(170, 170, 170));

    // Past ~85% the separate puffs stop reading as cloud at all, so lay a
    // sheet across the top and let them break up its underside.
    //
    // The sheet has to reach BELOW the status plate, hence the STATUS_Y term.
    // Ending it at `depth` alone works on emery, where the plate sits at y=2 —
    // but on gabbro the plate is at y=38, and a lid stopping at y=34 left a
    // light-grey arc stranded in the crescent above it, separated from the
    // overcast sky by a band of black. It read as a rendering fault, not as
    // weather.
    if (cover >= 85) {
        int depth = 12 + ((cover - 85) * 22) / 15;
        graphics_fill_rect(ctx, GRect(0, 0, w, STATUS_Y + depth), 0, GCornerNone);
    }

    int slot = w / n;
    for (int i = 0; i < n; i++) {
        int r = base_r - (i % 3);
        if (r < 3) r = 3;
        int room = slot - 2 * r;
        if (room < 1) room = 1;
        int cx = i * slot + r + ((frame * 3 + i * 17) % room);
        // Start below the status plate, which is opaque and nearly full width.
        int cy = STATUS_Y + 30 + (i * 23) % 44;
        graphics_fill_circle(ctx, GPoint(cx, cy), r);
        graphics_fill_circle(ctx, GPoint(cx + r + 1, cy + 3), r - 2);
        graphics_fill_circle(ctx, GPoint(cx - r - 1, cy + 3), r - 2);
    }
}

static void draw_precip(GContext *ctx, GRect bounds, WeatherCat cat, int frame) {
    if (cat == WCAT_RAIN || cat == WCAT_STORM) {
        graphics_context_set_stroke_color(ctx, GColorFromRGB(85, 170, 170));
        for (int i = 0; i < 22; i++) {
            int x = (i * 37 + frame * 7) % bounds.size.w;
            int y = 20 + (i * 23 + frame * 11) % (SKY_BOTTOM_Y - 10);
            graphics_draw_line(ctx, GPoint(x, y), GPoint(x - 2, y + 6));
        }
    } else if (cat == WCAT_SNOW) {
        graphics_context_set_fill_color(ctx, GColorWhite);
        for (int i = 0; i < 18; i++) {
            int x = (i * 41 + frame * 5) % bounds.size.w;
            int y = 20 + (i * 29 + frame * 9) % (SKY_BOTTOM_Y - 10);
            graphics_fill_rect(ctx, GRect(x, y, 2, 2), 0, GCornerNone);
        }
    }
}

// ============================================================================
// DRAWING: UI TEXT (time / battery / weather / sunrise-sunset)
// ============================================================================


static void draw_label_outlined(GContext *ctx, const char *text, GFont font, GRect rect,
                                GTextAlignment align, GColor color, int r) {
    graphics_context_set_text_color(ctx, GColorBlack);
    for (int dy = -r; dy <= r; dy++) {
        for (int dx = -r; dx <= r; dx++) {
            if ((dx == 0 && dy == 0) || (dx * dx + dy * dy) > r * r) continue;
            GRect o = rect;
            o.origin.x += dx;
            o.origin.y += dy;
            graphics_draw_text(ctx, text, font, o, GTextOverflowModeTrailingEllipsis, align, NULL);
        }
    }
    graphics_context_set_text_color(ctx, color);
    graphics_draw_text(ctx, text, font, rect, GTextOverflowModeTrailingEllipsis, align, NULL);
}

// Small text keeps a plain drop shadow: at 14px a 1px keyline on all sides
// closes up the counters (the holes in 0, 6, 8) and the glyphs turn to mush.
static void draw_label(GContext *ctx, const char *text, GFont font, GRect rect,
                       GTextAlignment align, GColor color) {
    GRect shadow = rect;
    shadow.origin.x += 1;
    shadow.origin.y += 1;
    graphics_context_set_text_color(ctx, GColorBlack);
    graphics_draw_text(ctx, text, font, shadow, GTextOverflowModeTrailingEllipsis, align, NULL);
    graphics_context_set_text_color(ctx, color);
    graphics_draw_text(ctx, text, font, rect, GTextOverflowModeTrailingEllipsis, align, NULL);
}

static void draw_battery_icon(GContext *ctx, GPoint origin) {
    GColor c = GColorGreen;
    if (s_battery_level <= 20) c = GColorRed;
    else if (s_battery_level <= 40) c = GColorYellow;

    graphics_context_set_stroke_color(ctx, GColorWhite);
    graphics_draw_rect(ctx, GRect(origin.x, origin.y, 16, 8));
    graphics_context_set_fill_color(ctx, GColorWhite);
    graphics_fill_rect(ctx, GRect(origin.x + 16, origin.y + 2, 2, 4), 0, GCornerNone);

    int fill_w = (14 * s_battery_level) / 100;
    graphics_context_set_fill_color(ctx, c);
    graphics_fill_rect(ctx, GRect(origin.x + 1, origin.y + 1, fill_w, 6), 0, GCornerNone);
}

static void draw_sun_glyph(GContext *ctx, GPoint c, bool rising) {
    int cy = c.y + 2;
    graphics_context_set_fill_color(ctx, GColorChromeYellow);
    graphics_fill_circle(ctx, GPoint(c.x, cy), 4);
    graphics_context_set_fill_color(ctx, GColorYellow);
    graphics_fill_circle(ctx, GPoint(c.x, cy), 2);

    graphics_context_set_fill_color(ctx, GColorWhite);
    int ay = cy - 8;
    if (rising) {
        graphics_fill_rect(ctx, GRect(c.x,     ay,     1, 1), 0, GCornerNone);
        graphics_fill_rect(ctx, GRect(c.x - 1, ay + 1, 3, 1), 0, GCornerNone);
    } else {
        graphics_fill_rect(ctx, GRect(c.x - 1, ay,     3, 1), 0, GCornerNone);
        graphics_fill_rect(ctx, GRect(c.x,     ay + 1, 1, 1), 0, GCornerNone);
    }
}

static void draw_ui(GContext *ctx, GRect bounds) {
    int w = bounds.size.w;

    // A dark plate behind the status row. Clouds are light grey and drift high,
    // so on an overcast day white status text sat on light grey with only a
    // one-pixel shadow. A plate fixes it for every sky at once.
    {
        GRect plate = GRect(STATUS_PLATE_X, STATUS_Y - 1, w - 2 * STATUS_PLATE_X, 18);
        graphics_context_set_fill_color(ctx, GColorBlack);
        graphics_fill_rect(ctx, plate, 3, GCornersAll);
        graphics_context_set_stroke_color(ctx, GColorFromRGB(170, 170, 170));
        graphics_draw_round_rect(ctx, plate, 3);
    }

    if (s_show_battery) {
        draw_battery_icon(ctx, GPoint(STATUS_INSET, STATUS_Y + 4));
        static char batt_buf[6];
        snprintf(batt_buf, sizeof(batt_buf), "%d%%", s_battery_level);
        draw_label(ctx, batt_buf, fonts_get_system_font(FONT_KEY_GOTHIC_14),
                   GRect(STATUS_INSET + 22, STATUS_Y, 40, 16), GTextAlignmentLeft, GColorWhite);
    }

    if (s_show_weather) {
        static char weather_buf[24];
        char unit = s_temp_unit ? 'F' : 'C';
        if (s_have_weather) {
            snprintf(weather_buf, sizeof(weather_buf), "%d°%c", s_temperature, unit);
        } else {
            snprintf(weather_buf, sizeof(weather_buf), "--°%c", unit);
        }
        draw_label(ctx, weather_buf, fonts_get_system_font(FONT_KEY_GOTHIC_14),
                   GRect(w - WEATHER_RECT_W - STATUS_INSET, STATUS_Y, WEATHER_RECT_W, 16),
                   GTextAlignmentRight, GColorWhite);
    }

    {
        time_t dn = time(NULL);
        struct tm *dt = localtime(&dn);
        static char date_buf[16];
        if (dt) strftime(date_buf, sizeof(date_buf), DATE_FORMAT, dt);
        draw_label(ctx, date_buf, fonts_get_system_font(FONT_KEY_GOTHIC_14),
                   GRect(0, STATUS_Y, w, 16), GTextAlignmentCenter, GColorWhite);
    }

    time_t now = time(NULL);
    struct tm *t = localtime(&now);
    static char time_buf[8];
    if (t) format_clock_time(t->tm_hour * 60 + t->tm_min, time_buf, sizeof(time_buf));
    draw_label_outlined(ctx, time_buf, fonts_get_system_font(CLOCK_FONT),
                        GRect(0, CLOCK_RECT_Y, w, CLOCK_RECT_H), GTextAlignmentCenter,
                        GColorWhite, 2);

    if (s_show_suntimes) {
        // Open-Meteo hands these over as 24-hour "HH:MM". Reformat rather than
        // printing raw, so they follow the same 12/24-hour setting as the clock.
        static char rise_buf[8], set_buf[8];
        format_clock_time(s_sunrise_min, rise_buf, sizeof(rise_buf));
        format_clock_time(s_sunset_min, set_buf, sizeof(set_buf));

        int row_y = SUNROW_Y;
        draw_sun_glyph(ctx, GPoint(SUN_GLYPH_INSET, row_y + 8), true);
        draw_label_outlined(ctx, rise_buf, fonts_get_system_font(SUNROW_FONT),
                            GRect(SUN_TEXT_INSET, row_y, SUNROW_TEXT_W, SUNROW_TEXT_H),
                            GTextAlignmentLeft, GColorWhite, 1);

        draw_sun_glyph(ctx, GPoint(w - SUN_GLYPH_INSET, row_y + 8), false);
        draw_label_outlined(ctx, set_buf, fonts_get_system_font(SUNROW_FONT),
                            GRect(w - SUN_TEXT_INSET - SUNROW_TEXT_W, row_y,
                                  SUNROW_TEXT_W, SUNROW_TEXT_H),
                            GTextAlignmentRight, GColorWhite, 1);
    }
}

// ============================================================================
// MAIN CANVAS UPDATE
// ============================================================================


static void canvas_update_proc(Layer *layer, GContext *ctx) {
    GRect bounds = layer_get_bounds(layer);

    time_t now = time(NULL);
    struct tm *t = localtime(&now);
    int cur_min = t ? (t->tm_hour * 60 + t->tm_min) : 0;

    SkyPhase phase = compute_sky_phase(cur_min, s_sunrise_min, s_sunset_min);
    int cover = cloud_cover_pct(s_weather_code);
    WeatherCat cat = effective_category(weather_category(s_weather_code), cover);
    Tone tone = tone_for(phase, cat);

    bool is_day = (phase == PHASE_DAY) ||
                  (phase == PHASE_DAWN && cur_min >= s_sunrise_min) ||
                  (phase == PHASE_DUSK && cur_min < s_sunset_min);

    update_season();
    update_holiday(cur_min, s_sunrise_min, s_sunset_min);

    GColor sky_top, sky_mid, sky_bottom;
    get_sky_colors(phase, cat, &sky_top, &sky_mid, &sky_bottom);

    // Sun: up between sunrise and sunset. Moon: its transit is set by its
    // PHASE, not the clock — the phase angle IS its angular distance from the
    // sun — so it lags by (phase fraction) of a day.
    int age1000 = moon_age_frac1000();
    int solar_noon = (s_sunrise_min + s_sunset_min) / 2;
    int moon_transit = (solar_noon + (age1000 * 1440) / 1000) % 1440;
    int moon_rise = (moon_transit - 360 + 1440) % 1440;
    int moon_set = (moon_transit + 360) % 1440;

    bool sun_up = minute_in_window(cur_min, s_sunrise_min, s_sunset_min);
    bool moon_up = minute_in_window(cur_min, moon_rise, moon_set);

    draw_sky(ctx, bounds, sky_top, sky_mid, sky_bottom);

    if (!is_day) draw_stars(ctx, s_frame);

    // One body at a time: they would overlap if both were drawn when up
    // together. Neither being up leaves the sky correctly empty.
    if (sun_up) {
        draw_celestial_body(ctx, true, arc_frac1000(cur_min, s_sunrise_min, s_sunset_min), age1000);
    } else if (moon_up) {
        draw_celestial_body(ctx, false, arc_frac1000(cur_min, moon_rise, moon_set), age1000);
    }

    draw_clouds(ctx, bounds, s_frame, cover);

    draw_holiday_sky(ctx, phase);

    // --- behind the town ---
    draw_treeline(ctx, tone);
#if HAS_LANDMARKS
    draw_steeple(ctx, STEEPLE_X, STEEPLE_BASE, tone);
    draw_water_tower(ctx, TOWER_X, TOWER_BASE, tone);
#endif

    // --- the street, then the row on top of it ---
    draw_street(ctx, tone);

    // The flats keep to the sun — nobody switches the bedroom light on because
    // it is raining — while the display glass follows the light level, so a
    // shop open on a wet afternoon is lit. flat_mask() is anchored on sunset
    // and returns 0 by its own arithmetic anywhere in the middle of the day,
    // so the two stay independent even though `dark` now includes dusk.
    bool dark = is_dark_now(phase);
    bool want = lights_wanted(phase);
    for (int i = 0; i < SHOP_COUNT; i++) {
        uint8_t lit = dark ? flat_mask(i, cur_min, s_sunset_min) : 0;
        bool open_now = want && shop_is_open(i, cur_min);
        draw_shop(ctx, &SHOPS[i], tone, lit, open_now);
    }

    draw_holiday_facades(ctx, phase);

    // Street furniture and signage compete for the same narrow band, and the
    // signage wins: full-height lampposts put their globes squarely on the
    // sign boards. The posts stand on the seams *between* storefronts, where
    // the only thing at globe height is two sign frames meeting; the trees are
    // short enough that their crowns clear the boards entirely. Positions are
    // per-platform tables — see LAMPS / TREES.
    // Municipal lamps are on a photocell, not a light meter: dusk to dawn,
    // plus a midday thunderstorm, which is the one daytime sky genuinely dark
    // enough to trip one. Rain and overcast are not — streetlights burning
    // over a merely grey afternoon is the tell of a face with no daylight
    // state at all.
    bool lamps_on = dark || cat == WCAT_STORM;
    for (int i = 0; i < LAMP_COUNT; i++) {
        draw_lamppost(ctx, LAMPS[i].x, GROUND_Y - 1, LAMPS[i].h, lamps_on);
    }
    for (int i = 0; i < TREE_COUNT; i++) {
        draw_tree(ctx, TREES[i].x, GROUND_Y - 1, TREES[i].h, TREES[i].r, tone);
    }
    draw_hydrant(ctx, HYDRANT_X, GROUND_Y - 1, tone);
    draw_mailbox(ctx, MAILBOX_X, GROUND_Y - 1, tone);

    // Pumpkins, presents and the tree stand on the sidewalk against the shops,
    // so they go down before the vehicles, which pass in front of them.
    draw_holiday_street(ctx, phase);

    // Traffic first so it can report the stretch of kerb it is covering; any
    // parked car there is then left out, because the two cannot share it.
    int busy_x0, busy_x1;
    draw_traffic(ctx, bounds, cur_min, s_sunrise_min, s_sunset_min,
                 &busy_x0, &busy_x1);
#if HAS_CARS
    draw_parked(ctx, cur_min, is_day, busy_x0, busy_x1);
#endif

    draw_holiday_front(ctx, phase);

    draw_precip(ctx, bounds, cat, s_frame);

    draw_ui(ctx, bounds);
}

// ============================================================================
// TIME / TICK
// ============================================================================


static void tick_handler(struct tm *tick_time, TimeUnits units_changed) {
    s_frame++;

    if (tick_time->tm_min % 30 == 0) {
        DictionaryIterator *iter;
        if (app_message_outbox_begin(&iter) == APP_MSG_OK) {
            dict_write_uint8(iter, MESSAGE_KEY_REQUEST_WEATHER, 1);
            app_message_outbox_send();
        }
    }

    if (s_canvas_layer) layer_mark_dirty(s_canvas_layer);
}

// ============================================================================
// APPMESSAGE (weather + sunrise/sunset)
// ============================================================================


// Reads a Clay setting that may arrive as an int (toggle) or a string
// (select). Returns true if the key was present.
static bool read_setting_int(DictionaryIterator *it, uint32_t key, int *out, int lo, int hi) {
    Tuple *t = dict_find(it, key);
    if (!t) return false;
    int v;
    if (t->type == TUPLE_CSTRING) {
        const char *s = t->value->cstring;
        v = (s && *s) ? (*s - '0') : lo;
    } else {
        v = (int)t->value->int32;
    }
    if (v < lo || v > hi) v = lo;
    *out = v;
    return true;
}

static bool read_setting_bool(DictionaryIterator *it, uint32_t key, bool *out) {
    int v = 0;
    if (!read_setting_int(it, key, &v, 0, 1)) return false;
    *out = (v != 0);
    return true;
}

static void inbox_received_callback(DictionaryIterator *iterator, void *context) {
    Tuple *temp_tuple = dict_find(iterator, MESSAGE_KEY_TEMPERATURE);
    Tuple *cond_tuple = dict_find(iterator, MESSAGE_KEY_CONDITIONS);
    Tuple *code_tuple = dict_find(iterator, MESSAGE_KEY_WEATHER_CODE);
    Tuple *cover_tuple = dict_find(iterator, MESSAGE_KEY_CLOUD_COVER);
    Tuple *sunrise_tuple = dict_find(iterator, MESSAGE_KEY_SUNRISE);
    Tuple *sunset_tuple = dict_find(iterator, MESSAGE_KEY_SUNSET);

    if (temp_tuple) s_temperature = (int)temp_tuple->value->int32;
    if (cond_tuple) {
        strncpy(s_conditions, cond_tuple->value->cstring, sizeof(s_conditions) - 1);
        s_conditions[sizeof(s_conditions) - 1] = '\0';
    }
    if (code_tuple) s_weather_code = (int)code_tuple->value->int32;
    if (cover_tuple) {
        int c = (int)cover_tuple->value->int32;
        s_cloud_cover = (c < 0) ? 0 : (c > 100 ? 100 : c);
    }
    if (temp_tuple || cond_tuple) s_have_weather = true;

    if (sunrise_tuple) {
        strncpy(s_sunrise_str, sunrise_tuple->value->cstring, sizeof(s_sunrise_str) - 1);
        s_sunrise_str[sizeof(s_sunrise_str) - 1] = '\0';
        int mins = parse_hhmm_to_minutes(s_sunrise_str);
        if (mins >= 0) s_sunrise_min = mins;
    }
    if (sunset_tuple) {
        strncpy(s_sunset_str, sunset_tuple->value->cstring, sizeof(s_sunset_str) - 1);
        s_sunset_str[sizeof(s_sunset_str) - 1] = '\0';
        int mins = parse_hhmm_to_minutes(s_sunset_str);
        if (mins >= 0) s_sunset_min = mins;
    }

    // Clay sends toggles as ints but selects as strings, so accept either.
    bool settings_changed = false;
    settings_changed |= read_setting_int(iterator, MESSAGE_KEY_TempUnit, &s_temp_unit, 0, 1);
    settings_changed |= read_setting_int(iterator, MESSAGE_KEY_TimeFormat, &s_time_format, 0, 2);
    settings_changed |= read_setting_bool(iterator, MESSAGE_KEY_ShowBattery, &s_show_battery);
    settings_changed |= read_setting_bool(iterator, MESSAGE_KEY_ShowSunTimes, &s_show_suntimes);
    settings_changed |= read_setting_bool(iterator, MESSAGE_KEY_ShowWeather, &s_show_weather);
    settings_changed |= read_setting_bool(iterator, MESSAGE_KEY_ShowHolidays, &s_show_holidays);
    if (settings_changed) save_settings();
    if (temp_tuple || cond_tuple || code_tuple || cover_tuple ||
        sunrise_tuple || sunset_tuple) {
        save_weather();
    }

    if (s_canvas_layer) layer_mark_dirty(s_canvas_layer);
}

static void inbox_dropped_callback(AppMessageResult reason, void *context) {
    APP_LOG(APP_LOG_LEVEL_ERROR, "Message dropped: %d", reason);
}

static void outbox_failed_callback(DictionaryIterator *iterator, AppMessageResult reason, void *context) {
    APP_LOG(APP_LOG_LEVEL_ERROR, "Outbox send failed: %d", reason);
}

static void outbox_sent_callback(DictionaryIterator *iterator, void *context) {}

// ============================================================================
// BATTERY
// ============================================================================


static void battery_callback(BatteryChargeState state) {
    s_battery_level = state.charge_percent;
    if (s_canvas_layer) layer_mark_dirty(s_canvas_layer);
}

// ============================================================================
// WINDOW LIFECYCLE
// ============================================================================


static void main_window_load(Window *window) {
    Layer *window_layer = window_get_root_layer(window);
    GRect bounds = layer_get_bounds(window_layer);

    s_canvas_layer = layer_create(bounds);
    layer_set_update_proc(s_canvas_layer, canvas_update_proc);
    layer_add_child(window_layer, s_canvas_layer);
}

static void main_window_unload(Window *window) {
    layer_destroy(s_canvas_layer);
    // The tick handler guards on this pointer, so it has to actually become
    // null — otherwise a tick landing between unload and deinit marks a freed
    // layer dirty.
    s_canvas_layer = NULL;
}

// ============================================================================
// APP LIFECYCLE
// ============================================================================


static void init(void) {
    // Restore settings AND the last known weather/sun times before the first
    // draw, so the watchface never flashes defaults while waiting for the
    // phone to connect.
    load_settings();
    load_weather();

    s_main_window = window_create();
    window_set_background_color(s_main_window, GColorBlack);
    window_set_window_handlers(s_main_window, (WindowHandlers) {
        .load = main_window_load,
        .unload = main_window_unload,
    });
    window_stack_push(s_main_window, true);

    tick_timer_service_subscribe(MINUTE_UNIT, tick_handler);
    battery_state_service_subscribe(battery_callback);
    battery_callback(battery_state_service_peek());

    app_message_register_inbox_received(inbox_received_callback);
    app_message_register_inbox_dropped(inbox_dropped_callback);
    app_message_register_outbox_failed(outbox_failed_callback);
    app_message_register_outbox_sent(outbox_sent_callback);
    app_message_open(256, 256);
}

static void deinit(void) {
    tick_timer_service_unsubscribe();
    battery_state_service_unsubscribe();
    window_destroy(s_main_window);
}

int main(void) {
    init();
    app_event_loop();
    deinit();
    return 0;
}
